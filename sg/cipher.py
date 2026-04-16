"""Packet encryption (port of SG/Cipher.go)."""

from __future__ import annotations

_KEY1 = b"NexonInc.NexonInc.NexonInc.NexonInc."
KEY1 = bytearray(_KEY1)
KEY2 = bytearray(256 * 4)
for i in range(256):
    KEY2[i * 4] = i
    KEY2[i * 4 + 1] = i
    KEY2[i * 4 + 2] = i
    KEY2[i * 4 + 3] = i


def crypt(buffer_sliced: bytearray | memoryview, key_sliced: bytes | bytearray) -> None:
    """XOR buffer with repeating key in-place."""
    kl = len(key_sliced)
    for i in range(len(buffer_sliced)):
        buffer_sliced[i] ^= key_sliced[i % kl]


def decrypt_packet(bufferf: bytearray) -> tuple[bytearray, bool]:
    """Decrypt SG frame. bufferf is full frame including 2 trailing checksum bytes."""
    if len(bufferf) < 2:
        return bufferf, False
    bl = len(bufferf) - 2
    buf = memoryview(bufferf)[:bl]

    if len(buf) < 6:
        return bytearray(buf), True

    c_sum = 0
    for i in range(len(bufferf[3:]) - 1):
        c_sum = (c_sum + bufferf[3 + i]) & 0xFF
    if c_sum != 0:
        return bytearray(buf), False

    reminder = len(buf[5:]) % 9
    it = (len(buf[5:]) - reminder) // 9

    keypos = int(buf[4]) * 4
    crypt(buf[5:], KEY2[keypos : keypos + 4])
    for i in range(it):
        if (i & 0xFF) != buf[4]:
            keypos = (i % 256) * 4
            crypt(buf[5 + i * 9 : 5 + i * 9 + 9], KEY2[keypos : keypos + 4])

    if reminder > 0 and (it & 0xFF) != buf[4]:
        keypos = (it % 256) * 4
        crypt(buf[5 + it * 9 : 5 + it * 9 + reminder], KEY2[keypos : keypos + 4])
    crypt(buf[5:], KEY1[0:36])
    buf[4] = buf[3]

    c_sum = 0
    for i in range(len(buf[4:])):
        c_sum = (c_sum + buf[4 + i]) & 0xFF
    c_sum = (c_sum + bufferf[len(bufferf) - 1]) & 0xFF
    if c_sum != 0:
        return bytearray(buf[4:bl]), False

    return bytearray(buf[4:bl]), True


def encrypt_packet(bufferf: bytearray, packet_num: int) -> bytearray:
    """Encrypt in-place on bufferf; last 2 bytes are checksum slots. packet_num 0-255."""
    if len(bufferf) < 2:
        return bufferf
    bl = len(bufferf) - 2
    buffer = memoryview(bufferf)[:bl]

    buffer[4] = packet_num & 0xFF

    if bl < 6:
        return bufferf

    c_sum = buffer[3]
    for i in range(len(buffer[5:])):
        c_sum = (c_sum + buffer[5 + i]) & 0xFF
    c_sum = (255 - c_sum) & 0xFF
    bufferf[len(bufferf) - 1] = (c_sum + 1) & 0xFF

    reminder = len(buffer[5:]) % 9
    it = (len(buffer[5:]) - reminder) // 9

    crypt(buffer[5:], KEY1[0:36])
    keypos = int(buffer[4]) * 4
    crypt(buffer[5:], KEY2[keypos : keypos + 4])
    for i in range(it):
        if (i & 0xFF) != (packet_num & 0xFF):
            keypos = (i % 256) * 4
            crypt(buffer[5 + i * 9 : 5 + i * 9 + 9], KEY2[keypos : keypos + 4])

    if reminder > 0 and (it & 0xFF) != (packet_num & 0xFF):
        keypos = (it % 256) * 4
        crypt(buffer[5 + it * 9 : 5 + it * 9 + reminder], KEY2[keypos : keypos + 4])

    c_sum = 0
    for i in range(len(buffer[3:])):
        c_sum = (c_sum + buffer[3 + i]) & 0xFF
    c_sum = (255 - c_sum) & 0xFF
    bufferf[len(bufferf) - 2] = (c_sum + 1) & 0xFF

    return bufferf


def should_decrypt_receive(op: int) -> bool:
    """Opcode at buffer[3] — matches SG/SGPacket.go ReadPacketFromStream."""
    return op > 13 or (1 < op < 5) or (6 < op < 13)


def should_encrypt_send(op: int) -> bool:
    """Matches LoginServer/LClient.go and GameServer/GClient.go Send()."""
    return op > 13 or (0 < op < 3) or (3 < op < 11)
