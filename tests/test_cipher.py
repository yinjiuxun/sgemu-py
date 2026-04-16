"""Tests for sg.cipher (encrypt/decrypt, keys, opcode rules)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from sg.cipher import (
    KEY1,
    KEY2,
    crypt,
    decrypt_packet,
    encrypt_packet,
    should_decrypt_receive,
    should_encrypt_send,
)
from sg.sg_packet import SGPacket


def test_key1_constant() -> None:
    assert bytes(KEY1) == b"NexonInc.NexonInc.NexonInc.NexonInc."
    assert len(KEY1) == 36


def test_key2_constant() -> None:
    assert len(KEY2) == 1024
    for i in range(256):
        assert KEY2[i * 4 : i * 4 + 4] == bytes([i, i, i, i])


def test_crypt_xor() -> None:
    buf = bytearray([0xFF, 0x00, 0xAA])
    key = b"\x0F\xF0"
    crypt(buf, key)
    assert buf == bytearray([0xF0, 0xF0, 0xAA ^ 0x0F])


def test_crypt_idempotent() -> None:
    buf = bytearray(b"hello")
    key = b"xy"
    orig = bytes(buf)
    crypt(buf, key)
    crypt(buf, key)
    assert buf == bytearray(orig)


def test_encrypt_decrypt_roundtrip() -> None:
    pkt = SGPacket(32)
    pkt.write_header(14)
    pkt.write_byte(0x42)
    pkt.write_byte(0x43)
    pkt.w_skip(2)
    original_after_op = bytes(pkt.buffer[5:7])
    frame = bytearray(pkt.buffer[: pkt.index])
    encrypt_packet(frame, 0)
    decrypted, ok = decrypt_packet(bytearray(frame))
    assert ok
    assert decrypted[0] == 14
    assert bytes(decrypted[1:3]) == original_after_op


@pytest.mark.parametrize("packet_num", [0, 1, 127, 255])
def test_encrypt_decrypt_various_keys(packet_num: int) -> None:
    pkt = SGPacket(32)
    pkt.write_header(14)
    pkt.write_byte(0x11)
    pkt.write_byte(0x22)
    pkt.w_skip(2)
    orig = bytes(pkt.buffer[5:7])
    frame = bytearray(pkt.buffer[: pkt.index])
    encrypt_packet(frame, packet_num)
    decrypted, ok = decrypt_packet(bytearray(frame))
    assert ok
    assert decrypted[0] == 14
    assert bytes(decrypted[1:3]) == orig


def test_should_decrypt_receive() -> None:
    """Matches SG/SGPacket.go: op > 13 or (1 < op < 5) or (6 < op < 13)."""
    assert should_decrypt_receive(14) is True
    assert should_decrypt_receive(0) is False
    assert should_decrypt_receive(1) is False
    assert should_decrypt_receive(2) is True
    assert should_decrypt_receive(4) is True
    assert should_decrypt_receive(5) is False
    assert should_decrypt_receive(7) is True
    assert should_decrypt_receive(13) is False


def test_should_encrypt_send() -> None:
    assert should_encrypt_send(14) is True
    assert should_encrypt_send(0) is False
    assert should_encrypt_send(1) is True
    assert should_encrypt_send(2) is True
    assert should_encrypt_send(3) is False
    assert should_encrypt_send(4) is True
    assert should_encrypt_send(10) is True
    assert should_encrypt_send(11) is False
