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

from snagrecover.protocols.openocd import OpenOCD
from snagrecover.firmware.firmware import run_firmware


def main():
	openocd = OpenOCD()

	run_firmware(openocd, "spl")
	run_firmware(openocd, "u-boot")

	openocd.exit()
