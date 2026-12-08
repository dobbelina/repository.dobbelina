"""AES-GCM with 96-bit IVs and 128-bit tags, using the bundled AES primitive.

Encrypt returns (ciphertext, tag). Decrypt authenticates before returning plaintext.
Callers supply their key, IV and optional additional authenticated data.
"""
import binascii
import hmac
import struct
from array import array

from . import pyaes


def _integer(block):
    return int(binascii.hexlify(block), 16)


def _block(value):
    return binascii.unhexlify("{0:032x}".format(value))


def _xor(left, right):
    return bytes(bytearray(a ^ b for a, b in zip(bytearray(left), bytearray(right))))


def _multiply(left, right):
    # GCM's GF(2^128), with the reduction polynomial from NIST SP 800-38D.
    result = 0
    for bit in range(127, -1, -1):
        if (left >> bit) & 1:
            result ^= right
        right = (right >> 1) ^ (0xe1000000000000000000000000000000 if right & 1 else 0)
    return result


def _ghash(hash_key, aad, ciphertext):
    value = 0
    for data in (aad, ciphertext):
        for offset in range(0, len(data), 16):
            block = data[offset:offset + 16].ljust(16, b"\x00")
            value = _multiply(value ^ _integer(block), hash_key)
    lengths = struct.pack(">QQ", len(aad) * 8, len(ciphertext) * 8)
    return _block(_multiply(value ^ _integer(lengths), hash_key))


def _crypt(cipher, iv, data):
    result = []
    for offset in range(0, len(data), 16):
        counter = iv + struct.pack(">I", offset // 16 + 2)
        result.append(_xor(data[offset:offset + 16], _aes_block(cipher, counter)))
    return b"".join(result)


def _tag(cipher, iv, aad, ciphertext):
    hash_key = _integer(_aes_block(cipher, b"\x00" * 16))
    return _xor(_aes_block(cipher, iv + b"\x00\x00\x00\x01"), _ghash(hash_key, aad, ciphertext))


def _aes_block(cipher, data):
    block = array('B', data)
    cipher.encrypt_block(block)
    return block.tobytes() if hasattr(block, 'tobytes') else block.tostring()


def encrypt(key, iv, plaintext, aad=b""):
    if len(iv) != 12:
        raise ValueError("AES-GCM requires a 12-byte IV")
    cipher = pyaes.AES(key)
    ciphertext = _crypt(cipher, iv, plaintext)
    return ciphertext, _tag(cipher, iv, aad, ciphertext)


def decrypt(key, iv, ciphertext, tag, aad=b""):
    if len(iv) != 12 or len(tag) != 16:
        raise ValueError("AES-GCM requires a 12-byte IV and a 16-byte tag")
    cipher = pyaes.AES(key)
    if not hmac.compare_digest(_tag(cipher, iv, aad, ciphertext), tag):
        raise ValueError("AES-GCM authentication failed")
    return _crypt(cipher, iv, ciphertext)


