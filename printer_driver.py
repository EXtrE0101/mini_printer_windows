"""
Universal Bluetooth Thermal Printer Driver for WalkPrint and Mini Printers.
Supports:
- Bluetooth Serial (COM ports e.g. COM3/COM4 via PySerial)
- Bluetooth Low Energy (BLE via Bleak)
- Mode 1: ESC/POS 58mm Standard Raster Graphics (GS v 0) - DEFAULT
- Mode 2: WalkPrint / Cat GB01 Packet Protocol (0x51 0x78)
"""

import asyncio
import time
from typing import List, Optional, Callable, Dict, Any, Union
import serial
import serial.tools.list_ports

try:
    from bleak import BleakScanner, BleakClient
    BLEAK_AVAILABLE = True
except Exception:
    BLEAK_AVAILABLE = False

CRC8_TABLE = [
    0x00, 0x07, 0x0E, 0x09, 0x1C, 0x1B, 0x12, 0x15,
    0x38, 0x3F, 0x36, 0x31, 0x24, 0x23, 0x2A, 0x2D,
    0x70, 0x77, 0x7E, 0x79, 0x6C, 0x6B, 0x62, 0x65,
    0x48, 0x4F, 0x46, 0x41, 0x54, 0x53, 0x5A, 0x5D,
    0xE0, 0xE7, 0xEE, 0xE9, 0xFC, 0xFB, 0xF2, 0xF5,
    0xD8, 0xDF, 0xD6, 0xD1, 0xC4, 0xC3, 0xCA, 0xCD,
    0x90, 0x97, 0x9E, 0x99, 0x8C, 0x8B, 0x82, 0x85,
    0xA8, 0xAF, 0xA6, 0xA1, 0xB4, 0xB3, 0xBA, 0xBD,
    0xC7, 0xC0, 0xC9, 0xCE, 0xDB, 0xDC, 0xD5, 0xD2,
    0xFF, 0xF8, 0xF1, 0xF6, 0xE3, 0xE4, 0xED, 0xEA,
    0xB7, 0xB0, 0xB9, 0xBE, 0xAB, 0xAC, 0xA5, 0xA2,
    0x8F, 0x88, 0x81, 0x86, 0x93, 0x94, 0x9D, 0x9A,
    0x27, 0x20, 0x29, 0x2E, 0x3B, 0x3C, 0x35, 0x32,
    0x1F, 0x18, 0x11, 0x16, 0x03, 0x04, 0x0D, 0x0A,
    0x57, 0x50, 0x59, 0x5E, 0x4B, 0x4C, 0x45, 0x42,
    0x6F, 0x68, 0x61, 0x66, 0x73, 0x74, 0x7D, 0x7A,
    0x89, 0x8E, 0x87, 0x80, 0x95, 0x92, 0x9B, 0x9C,
    0xB1, 0xB6, 0xBF, 0xB8, 0xAD, 0xAA, 0xA3, 0xA4,
    0xF9, 0xFE, 0xF7, 0xF0, 0xE5, 0xE2, 0xEB, 0xEC,
    0xC1, 0xC6, 0xCF, 0xC8, 0xDD, 0xDA, 0xD3, 0xD4,
    0x69, 0x6E, 0x67, 0x60, 0x75, 0x72, 0x7B, 0x7C,
    0x51, 0x56, 0x5F, 0x58, 0x4D, 0x4A, 0x43, 0x44,
    0x19, 0x1E, 0x17, 0x10, 0x05, 0x02, 0x0B, 0x0C,
    0x21, 0x26, 0x2F, 0x28, 0x3D, 0x3A, 0x33, 0x34,
    0x4E, 0x49, 0x40, 0x47, 0x52, 0x55, 0x5C, 0x5B,
    0x76, 0x71, 0x78, 0x7F, 0x6A, 0x6D, 0x64, 0x63,
    0x3E, 0x39, 0x30, 0x37, 0x22, 0x25, 0x2C, 0x2B,
    0x06, 0x01, 0x08, 0x0F, 0x1A, 0x1D, 0x14, 0x13,
    0xAE, 0xA9, 0xA0, 0xA7, 0xB2, 0xB5, 0xBC, 0xBB,
    0x96, 0x91, 0x98, 0x9F, 0x8A, 0x8D, 0x84, 0x83,
    0xDE, 0xD9, 0xD0, 0xD7, 0xC2, 0xC5, 0xCC, 0xCB,
    0xE6, 0xE1, 0xE8, 0xEF, 0xFA, 0xFD, 0xF4, 0xF3
]

BIT_REVERSE = bytes([int(f"{i:08b}"[::-1], 2) for i in range(256)])

KNOWN_WRITE_CHARACTERISTICS = [
    "0000ae01-0000-1000-8000-00805f9b34fb",
    "0000ff02-0000-1000-8000-00805f9b34fb",
    "0000ff01-0000-1000-8000-00805f9b34fb",
    "0000fe01-0000-1000-8000-00805f9b34fb",
    "49535343-8841-43f4-a8d4-ecbe34729bb3",
    "00002af1-0000-1000-8000-00805f9b34fb",
]


def calculate_crc8(data: bytes) -> int:
    crc = 0x00
    for byte in data:
        crc = CRC8_TABLE[crc ^ byte]
    return crc


class DiscoveredPrinter:
    def __init__(self, name: str, address: str, conn_type: str = "serial"):
        self.name = name
        self.address = address
        self.conn_type = conn_type

    def __repr__(self):
        return f"{self.name} ({self.address}) [{self.conn_type.upper()}]"


class PrinterDriver:
    def __init__(self):
        self.conn_type: Optional[str] = None
        self.serial_port: Optional[serial.Serial] = None
        self.ble_client: Optional[Any] = None
        self.write_char_uuid: Optional[str] = None
        self.is_connected: bool = False
        self.protocol_mode: str = "escpos"    # Defaulting to ESC/POS
        self.energy_level: int = 0x78
        self.packet_delay: float = 0.008
        self.end_feed_lines: int = 6          # 6 lines blank feed for clean tear-off
        self.connected_device_name: str = ""
        self.connected_device_address: str = ""

    async def scan_devices(self, timeout: float = 4.0) -> List[DiscoveredPrinter]:
        results: List[DiscoveredPrinter] = []

        try:
            ports = serial.tools.list_ports.comports()
            for p in ports:
                desc = p.description or "Serial Port"
                is_bt = "bluetooth" in desc.lower() or "bthenum" in (p.hwid or "").lower()
                name = f"Bluetooth Printer ({p.device})" if is_bt else f"{p.device} - {desc}"
                results.append(DiscoveredPrinter(name=name, address=p.device, conn_type="serial"))
        except Exception:
            pass

        if BLEAK_AVAILABLE:
            try:
                ble_devices = await BleakScanner.discover(timeout=timeout)
                for d in ble_devices:
                    name = d.name or "BLE Device"
                    results.append(DiscoveredPrinter(name=name, address=d.address, conn_type="ble"))
            except Exception:
                pass

        return results

    async def connect(self, device_or_address: Union[str, DiscoveredPrinter, Any]) -> bool:
        await self.disconnect()

        target_address = ""
        target_name = "Printer"
        conn_type = "serial"

        if isinstance(device_or_address, DiscoveredPrinter):
            target_address = device_or_address.address
            target_name = device_or_address.name
            conn_type = device_or_address.conn_type
        elif isinstance(device_or_address, str):
            target_address = device_or_address.strip()
            target_name = f"Printer ({target_address})"
            if target_address.upper().startswith("COM"):
                conn_type = "serial"
            else:
                conn_type = "ble"
        elif hasattr(device_or_address, "address"):
            target_address = device_or_address.address
            target_name = getattr(device_or_address, "name", "BLE Printer")
            conn_type = "ble"

        if conn_type == "serial" or target_address.upper().startswith("COM"):
            return self._connect_serial(target_address, target_name)
        else:
            return await self._connect_ble(target_address, target_name)

    def _connect_serial(self, port_name: str, name: str) -> bool:
        try:
            self.serial_port = serial.Serial(
                port=port_name,
                baudrate=9600,
                timeout=2,
                write_timeout=5,
                rtscts=False,
                dsrdtr=False
            )
            self.serial_port.dtr = True
            self.serial_port.rts = True
            self.is_connected = True
            self.conn_type = "serial"
            self.connected_device_name = name
            self.connected_device_address = port_name
            return True
        except Exception as e:
            self.is_connected = False
            self.serial_port = None
            raise RuntimeError(f"Could not open port {port_name}: {e}")

    async def _connect_ble(self, address: str, name: str) -> bool:
        if not BLEAK_AVAILABLE:
            raise RuntimeError("Bleak is not available on this system.")

        try:
            self.ble_client = BleakClient(address)
            await self.ble_client.connect()

            if not self.ble_client.is_connected:
                return False

            self.write_char_uuid = None
            for service in self.ble_client.services:
                for char in service.characteristics:
                    char_uuid_lower = char.uuid.lower()
                    if char_uuid_lower in KNOWN_WRITE_CHARACTERISTICS:
                        self.write_char_uuid = char.uuid
                        break
                    if "write" in char.properties or "write-without-response" in char.properties:
                        if not self.write_char_uuid:
                            self.write_char_uuid = char.uuid
                if self.write_char_uuid and self.write_char_uuid.lower() in KNOWN_WRITE_CHARACTERISTICS:
                    break

            if not self.write_char_uuid:
                await self.disconnect()
                return False

            self.is_connected = True
            self.conn_type = "ble"
            self.connected_device_name = name
            self.connected_device_address = address
            return True
        except Exception as e:
            self.is_connected = False
            if self.ble_client:
                try:
                    await self.ble_client.disconnect()
                except Exception:
                    pass
            raise e

    async def disconnect(self):
        if self.serial_port:
            try:
                self.serial_port.close()
            except Exception:
                pass
            self.serial_port = None

        if self.ble_client:
            try:
                await self.ble_client.disconnect()
            except Exception:
                pass
            self.ble_client = None

        self.is_connected = False
        self.conn_type = None
        self.write_char_uuid = None

    def create_walkprint_packet(self, command: int, payload: bytes = b"") -> bytes:
        length = len(payload)
        packet = bytearray([0x51, 0x78, command, 0x00, length & 0xFF, 0x00])
        if payload:
            packet.extend(payload)
        crc = calculate_crc8(payload)
        packet.append(crc)
        packet.append(0xFF)
        return bytes(packet)

    async def _send_raw_bytes(self, data: bytes, chunk_size: int = 120, delay: float = 0.005):
        if not self.is_connected:
            raise RuntimeError("Printer is not connected.")

        if self.conn_type == "serial" and self.serial_port:
            self.serial_port.write(data)
            self.serial_port.flush()
        elif self.conn_type == "ble" and self.ble_client and self.write_char_uuid:
            for i in range(0, len(data), chunk_size):
                chunk = data[i:i + chunk_size]
                await self.ble_client.write_gatt_char(self.write_char_uuid, chunk, response=False)
                if delay > 0:
                    await asyncio.sleep(delay)

    async def set_energy(self, energy: int = 0x78):
        self.energy_level = max(0, min(255, energy))
        if self.protocol_mode == "walkprint":
            payload = bytes([self.energy_level])
            packet = self.create_walkprint_packet(0xBE, payload)
            await self._send_raw_bytes(packet)

    async def feed_paper(self, lines: int = 6):
        if not self.is_connected:
            raise RuntimeError("Printer is not connected.")

        if self.protocol_mode == "walkprint":
            payload = bytes([lines & 0xFF, 0x00])
            packet = self.create_walkprint_packet(0xA1, payload)
            await self._send_raw_bytes(packet)
        else:
            # ESC/POS feed: ESC d <lines> + newline
            esc_feed = bytes([0x1B, 0x64, max(1, min(255, lines))])
            await self._send_raw_bytes(esc_feed + b"\n")

    async def print_bitmap_rows(
        self,
        rows: List[bytes],
        progress_callback: Optional[Callable[[int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ):
        if not self.is_connected:
            raise RuntimeError("Printer is not connected.")

        total_rows = len(rows)
        if total_rows == 0:
            return

        if self.protocol_mode == "escpos":
            # 1. ESC @ (Init) + ESC 3 0 (0 Line Spacing for continuous raster)
            init_cmd = b"\x1B\x40\x1B\x33\x00"
            await self._send_raw_bytes(init_cmd)
            await asyncio.sleep(0.04)

            # 2. Send in contiguous GS v 0 blocks (40 rows per block for smooth thermal head pacing)
            block_size = 40
            for start_y in range(0, total_rows, block_size):
                if cancel_check and cancel_check():
                    break

                block_rows = rows[start_y:start_y + block_size]
                block_h = len(block_rows)
                raw_bytes = b"".join(block_rows)
                x_bytes = 48  # 384 dots / 8

                # GS v 0 0 xL xH yL yH data...
                header = bytes([
                    0x1D, 0x76, 0x30, 0x00,
                    x_bytes & 0xFF, (x_bytes >> 8) & 0xFF,
                    block_h & 0xFF, (block_h >> 8) & 0xFF
                ])
                await self._send_raw_bytes(header + raw_bytes)
                await asyncio.sleep(0.015)

                if progress_callback:
                    progress_callback(min(start_y + block_h, total_rows), total_rows)

            # 3. Feed clean blank lines at end for easy tear-off (6 lines)
            await asyncio.sleep(0.06)
            await self.feed_paper(lines=self.end_feed_lines)

        else:
            # WalkPrint / Cat Protocol Mode
            await self.set_energy(self.energy_level)
            await asyncio.sleep(0.04)

            quality_pkt = self.create_walkprint_packet(0xBD, bytes([0x23]))
            await self._send_raw_bytes(quality_pkt)
            await asyncio.sleep(0.04)

            for idx, row in enumerate(rows):
                if cancel_check and cancel_check():
                    break

                reversed_row = bytes([BIT_REVERSE[b] for b in row])
                packet = self.create_walkprint_packet(0xA2, reversed_row)
                await self._send_raw_bytes(packet)

                await asyncio.sleep(self.packet_delay)

                if progress_callback and (idx % 5 == 0 or idx == total_rows - 1):
                    progress_callback(idx + 1, total_rows)

            # Feed clean blank lines at end
            await asyncio.sleep(0.08)
            await self.feed_paper(lines=self.end_feed_lines)
