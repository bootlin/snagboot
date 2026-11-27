# This file is part of Snagboot
# Copyright (C) 2026 Bootlin
#
# Written by Romain Gantois <romain.gantois@bootlin.com> in 2026.
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation; either version 2
# of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA.

from snagrecover.config import recovery_config
from snagrecover.utils import cli_error

import os
import logging
import socket
import time

logger = logging.getLogger("snagrecover")

TCL_RPC_CMD_TOKEN = b"\x1a"


class OpenOCDError(Exception):
	def __init__(self, message, data=None):
		self.message = message
		self.data = data
		super().__init__(self.message)

	def __str__(self):
		return f"OpenOCD error: {self.message}"


class RPCTCLConnection:
	def __init__(self, address: str, port: int):
		self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
		self.timeout_s = 60

		try:
			self.sock.connect((address, port))
		except ConnectionRefusedError as e:
			raise ConnectionRefusedError(
				f"Failed to connect to TCP socket {address}:{port} is the OpenOCD server running?"
			) from e

	def drain(self):
		"""
		Collect messages from socket until TCL_RPC_CMD_TOKEN is received
		"""

		result = b""
		start_s = time.monotonic()
		while time.monotonic() - start_s < self.timeout_s:
			data = self.sock.recv(1)
			result += data
			if data == TCL_RPC_CMD_TOKEN:
				return result

		raise TimeoutError()

	def send_cmd(self, cmd: str, capture=True):
		self.sock.send(cmd.encode("utf-8") + TCL_RPC_CMD_TOKEN)
		if not capture:
			return

		return self.drain()


class OpenOCD:
	def __init__(self):
		try:
			host, port = recovery_config["args"]["openocd_socket"].split(":")
			port = int(port)
		except ValueError:
			cli_error("Invalid value passed for --openocd-socket")

		self.rpc_tcl = RPCTCLConnection(host, port)

	def send_cmd(self, cmd: str, capture=True):
		if capture:
			response = self.rpc_tcl.send_cmd("capture { " + cmd + " }", capture)
		else:
			self.rpc_tcl.send_cmd(cmd, capture)
			return

		logger.debug(f"OpenOCD: {response}")

		if (
			"Error:".encode("utf-8") in response
			or "timed out".encode("utf-8") in response
		):
			raise OpenOCDError(response.decode("utf-8"))

		return response

	def reset(self):
		self.send_cmd("reset init")

	def write_word(self, addr: int, value: bytes):
		logger.debug(f"Writing word 0x{value.hex()} to address 0x{addr:x}")
		self.send_cmd(f"mww 0x{addr:x} 0x{value.hex()}")

	def write_image(self, fw_path: str, addr: int):
		if not os.path.exists(fw_path):
			raise OpenOCDError(f"load_image: file {fw_path} doesn't exist!")

		fw_realpath = os.path.realpath(fw_path)
		if not os.path.exists(fw_realpath):
			raise OpenOCDError(f"load_image: file {fw_realpath} doesn't exist!")

		logger.info(f"Loading image {fw_realpath} to address 0x{addr:x}")
		self.send_cmd(f"load_image {fw_realpath} 0x{addr:x} bin")

	def watch_u32_read(self, addr: int):
		logger.debug(f"Adding u32 read watchpoint 0x{addr:x}")
		self.send_cmd(f"wp 0x{addr:x} 0x4 r")

	def remove_watch(self, addr: int):
		logger.debug(f"Removing u32 read watchpoint 0x{addr:x}")
		self.send_cmd(f"rwp 0x{addr:x}")

	def resume(self, addr: int = None):
		if addr is None:
			logger.info("Resuming")
			self.send_cmd("resume")
		else:
			logger.info(f"Resuming from 0x{addr:x}")
			self.send_cmd(f"resume 0x{addr:x}")

	def wait_for_halt(self, timeout: int = 10000):
		logger.debug(f"Waiting for halt, timeout = {timeout}")
		self.send_cmd(f"wait_halt {timeout}")

	def run_until_u32_read(self, run_addr: int, watch_addr: int):
		self.watch_u32_read(watch_addr)
		self.resume(run_addr)
		self.wait_for_halt()
		self.remove_watch(watch_addr)

	def exit(self):
		self.send_cmd("exit", capture=False)
