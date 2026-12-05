#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中育平台「云笔记 /update 目录」定时搬运脚本。

功能
----
每轮之间随机等待 10~30 分钟；UTC+8 时间 21:20–07:50 不发送任何请求：

1. ``GET /CloudNotes/api/Notes/GetAll``：找到名为 ``update`` 的文件夹；
2. ``GET /CloudNotes/api/Notes/GetByParentId``：列出该文件夹下的直接子节点；
3. 对其中每篇笔记调用 ``GET /CloudNotes/api/Resources/GetByFileId`` 取资源清单；
4. 按 Toolbox 的同步顺序下载**全部**资源；默认把每页整页截图合并为一个 PDF，
   保存到 ``./download/<时间戳>_<笔记名>_<id>.pdf``；
5. PDF 写入并校验成功后，先 ``MoveToRecycleBin`` 再 ``Delete``，从云端彻底删除；
6. 发现笔记后，后续每次操作前随机等待 1~5 秒（可配置）。

默认只保存 PDF；加 ``--full-download`` 后，除 PDF 外还会把
``snapshot.bin``、``page_mdb/data.mdb``、``res/image/*`` 等原始资源按
v1.3.3 原生目录结构保存到同一笔记目录。

只处理 ``update`` 的**直接子笔记**；若 update 下还有子文件夹，脚本会记录并跳过，
不会递归，以免误删范围扩大。

版本兼容
--------
脚本按 v1.1.0 的接口实现，并已对照 v1.3.3 复核：接口路径、参数、AES 加密方式
均未变化。v1.3.3 的 ``resourceList`` 新增 ``id/md5/pageName``，资源内容也从
「截图 + 页内图片」扩展为包含 ``snapshot.bin``、``page_mdb/data.mdb``、
``res/image/*`` 等完整笔记文件。脚本会按 Toolbox 的顺序请求全部资源：
默认只保留 PDF；``--full-download`` 同时保留全部原始资源。

PDF 说明
--------
* 默认生成的是 **截图版 PDF**：每页一张整页截图，按 A4 竖版居中排版；
  文字/笔迹以位图形式保留，不是 Toolbox 的矢量 PDF。
* 如需矢量笔迹、可复制文字和原始图片嵌入，请在 Toolbox 内使用其官方导出。
* 无论是否加 ``--full-download``，都会请求与 Toolbox ``syncLocalResources``
  相同的全部资源；默认只是不把非截图资源写入磁盘。
* PDF 输出依赖 Pillow；缺少时启动即提示，不会下载或删除任何笔记。
* 默认输出 ``download/<时间戳>_<笔记名>_<id>.pdf``；``--full-download`` 输出
  ``download/<时间戳>_<笔记名>_<id>/``，内含 ``note.pdf``、``manifest.json``
  和 ``files/<version>/<page>/...``。
* 某页缺少整页截图，或截图下载/PDF 写入失败时，本轮保留云端笔记不删除。

安全说明（重要）
----------------
默认是 **离线演示模式**，进程内会把 ``socket`` 全部封死，绝不可能向中育平台
或任何其它主机发起请求；数据来自脚本内置的内存假云端，用于完整演示/自测
「查询 → 下载 → 删除」流程。只有显式传入 ``--live`` 才会真正联网。

用法
----
    # 离线演示一轮（推荐先跑这个）
    python cloudnote_sync.py --once

    # 离线演示：按 10~30 分钟随机轮询（不联网）
    python cloudnote_sync.py

    # 真正执行（默认直接使用 Toolbox 默认地址，只需令牌）
    python cloudnote_sync.py --live --once -token <accessToken>

    # 如需改用其它学校地址
    python cloudnote_sync.py --live --once -token <accessToken> \
        --api-base-url http://其它学校.api.zykj.org

    # 也可以用环境变量提供令牌
    ZY_ACCESS_TOKEN=<accessToken> python cloudnote_sync.py --live --once

    # 同时保存 PDF 与 snapshot.bin/data.mdb 等全部原始资源
    python cloudnote_sync.py --live --once -token <accessToken> --full-download

    # 查看参数
    python cloudnote_sync.py --help

真实请求清单（--live）
-----------------------
* ``GET  {schoolApi}/CloudNotes/api/Notes/GetAll``
* ``GET  {schoolApi}/CloudNotes/api/Notes/GetByParentId?{AES密文}``
* ``GET  {schoolApi}/CloudNotes/api/Resources/GetByFileId?{AES密文}``
* ``GET  {OSS 资源直链}``                       （全部资源，顺序与 Toolbox 同步一致）
* ``POST {schoolApi}/CloudNotes/api/Notes/MoveToRecycleBin``（密文 JSON 数组）
* ``POST {schoolApi}/CloudNotes/api/Notes/Delete``           （密文 JSON 数组）

注意事项
--------
* 云笔记接口的 ``data`` 是 AES-128-ECB / PKCS7 / Base64 密文，key 与**当天日期**
  绑定；本脚本按 ``lib/core/config/app_config.dart`` 的算法逐次重新生成。
* 官方接口的 ``Delete`` 只能删除回收站内的节点，所以脚本固定先移入回收站，
  再彻底删除。
* 轮询间隔为 10~30 分钟随机；UTC+8 时间 21:20–07:50 不发送任何请求。
* 截图下载失败、或 PDF 生成/校验失败时，本轮**不删除**云端笔记。
* ``--full-download`` 时任一原始资源失败都会保留云端笔记；默认 PDF 模式下
  非截图资源失败只记录日志，只要 PDF 完整仍会按 PDF 备份删除。
* 默认 PDF 模式与 ``--full-download`` 都会按 Toolbox 的顺序请求全部资源，
  区别只在于是否把非截图资源写入本地。
* LIVE 模式尽量模拟 Toolbox 的 Dart/Dio：持久连接、Dart User-Agent、
  gzip、小写头和 5 次重定向；但 Python/OpenSSL 与 Dart 的底层指纹仍无法完全一致。
* LIVE 模式默认直接请求 Toolbox 默认地址 ``http://sxz.api.zykj.org``；
  其它学校请用 ``--api-base-url`` 或 ``ZY_API_BASE_URL`` 覆盖。
* 脚本不负责登录。令牌过期时接口会报错，请用 ``-token`` 传入新令牌
  （或更新 ``ZY_ACCESS_TOKEN``）后重启。
* 运行时请确保系统日期正确，否则 AES key 不匹配，接口会解密失败。
"""

from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import random
import socket
import sys
import time
from dataclasses import dataclass
from datetime import datetime, time as dt_time, timedelta, timezone
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

# 与 Toolbox 的 AppConfig.defaultApiBaseUrl 一致（v1.1.0 / v1.3.3 均为此地址）。
DEFAULT_API_BASE_URL = "http://sxz.api.zykj.org"
OSS_BASE = "http://friday-note.oss-cn-hangzhou.aliyuncs.com/"
DEFAULT_FOLDER_NAME = "update"
DEFAULT_DOWNLOAD_DIR = "download"
DEFAULT_MIN_INTERVAL = 600.0   # 10 分钟
DEFAULT_MAX_INTERVAL = 1800.0  # 30 分钟
DEFAULT_MIN_DELAY = 1.0
DEFAULT_MAX_DELAY = 5.0
DEFAULT_TIMEOUT_SECONDS = 40.0
TOOLBOX_CONNECT_TIMEOUT_SECONDS = 20.0

# Toolbox v1.3.3 的 pubspec 要求 Dart ^3.10.7；Dart HttpClient 默认 UA 形如：
#   Dart/<version> (dart:io)
# 这里只做“尽量接近”的模拟，允许用 --user-agent 覆盖。
TOOLBOX_USER_AGENT = "Dart/3.10.7 (dart:io)"

# 静默时段固定按 UTC+8 计算（不依赖运行机器时区）。
CN_TZ = timezone(timedelta(hours=8))
QUIET_START = dt_time(21, 20)
QUIET_END = dt_time(7, 50)

# PDF 模式：每页截图按 A4 竖版居中排版，200 DPI 在清晰度与内存占用之间取平衡。
PDF_PAGE_DPI = 200
PDF_PAGE_SIZE = (1654, 2339)  # A4 @ 200 DPI
PDF_PAGE_MARGIN = 48

LOG = logging.getLogger("zy-cloudnote")


# ---------------------------------------------------------------------------
# 加密：AES-128-ECB + PKCS7 + Base64（与 lib/core/crypto/zy_aes.dart 对齐）
# ---------------------------------------------------------------------------

SBOX: tuple[int, ...] = (
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
)

INV_SBOX: tuple[int, ...] = tuple(
    next(index for index, value in enumerate(SBOX) if value == byte)
    for byte in range(256)
)

RCON: tuple[int, ...] = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)

# 与 Dart 版 generateZyAesKey() 完全一致的字符表（60 个 ASCII 字符）。
ZY_KEY_TABLE = ":F0wKU!Qg3}UkbW+w[:9|D3-5h=:T;7t#_GZ4#G;~ZNSq{8;}QIP>'{q.lje"


class ZyCryptoError(ValueError):
    """云笔记密文解密失败。"""


def generate_zy_aes_key(day: datetime | None = None) -> str:
    """按日期生成 16 字符的 AES key（复刻 Dart 版 ``generateZyAesKey``）。"""
    day = day or datetime.now()
    mixed = 33 + day.day * day.month * 33
    head = chr((mixed % 94) + 33)

    tail_index = day.day + day.month
    tail = ZY_KEY_TABLE[tail_index] if tail_index < len(ZY_KEY_TABLE) else ZY_KEY_TABLE[-1]

    offset = (day.year * day.month * day.day) % len(ZY_KEY_TABLE)
    rotated = ZY_KEY_TABLE[offset:] + ZY_KEY_TABLE[:offset]
    return head + rotated[:14] + tail


def _aes_expand_key(key: bytes) -> list[list[int]]:
    """AES-128 密钥扩展，返回 11 组轮密钥（每组 16 字节）。"""
    if len(key) != 16:
        raise ValueError("AES-128 需要 16 字节密钥")
    words = [list(key[index : index + 4]) for index in range(0, 16, 4)]
    for index in range(4, 44):
        temp = words[index - 1][:]
        if index % 4 == 0:
            temp = [SBOX[temp[1]], SBOX[temp[2]], SBOX[temp[3]], SBOX[temp[0]]]
            temp[0] ^= RCON[index // 4 - 1]
        words.append([words[index - 4][position] ^ temp[position] for position in range(4)])
    return [sum(words[round_index * 4 : round_index * 4 + 4], []) for round_index in range(11)]


def _add_round_key(state: list[int], round_key: list[int]) -> None:
    for index in range(16):
        state[index] ^= round_key[index]


def _sub_bytes(state: list[int]) -> None:
    for index in range(16):
        state[index] = SBOX[state[index]]


def _inv_sub_bytes(state: list[int]) -> None:
    for index in range(16):
        state[index] = INV_SBOX[state[index]]


def _shift_rows(state: list[int]) -> None:
    for row in range(1, 4):
        indexes = [row, 4 + row, 8 + row, 12 + row]
        values = [state[index] for index in indexes]
        values = values[row:] + values[:row]
        for index, value in zip(indexes, values):
            state[index] = value


def _inv_shift_rows(state: list[int]) -> None:
    for row in range(1, 4):
        indexes = [row, 4 + row, 8 + row, 12 + row]
        values = [state[index] for index in indexes]
        values = values[-row:] + values[:-row]
        for index, value in zip(indexes, values):
            state[index] = value


def _gmul(left: int, right: int) -> int:
    """GF(2^8) 乘法，用于 MixColumns / InvMixColumns。"""
    product = 0
    for _ in range(8):
        if right & 1:
            product ^= left
        high_bit = left & 0x80
        left = (left << 1) & 0xFF
        if high_bit:
            left ^= 0x1B
        right >>= 1
    return product


def _mix_columns(state: list[int]) -> None:
    for column in range(4):
        base = column * 4
        a0, a1, a2, a3 = state[base : base + 4]
        state[base + 0] = _gmul(a0, 2) ^ _gmul(a1, 3) ^ a2 ^ a3
        state[base + 1] = a0 ^ _gmul(a1, 2) ^ _gmul(a2, 3) ^ a3
        state[base + 2] = a0 ^ a1 ^ _gmul(a2, 2) ^ _gmul(a3, 3)
        state[base + 3] = _gmul(a0, 3) ^ a1 ^ a2 ^ _gmul(a3, 2)


def _inv_mix_columns(state: list[int]) -> None:
    for column in range(4):
        base = column * 4
        a0, a1, a2, a3 = state[base : base + 4]
        state[base + 0] = _gmul(a0, 14) ^ _gmul(a1, 11) ^ _gmul(a2, 13) ^ _gmul(a3, 9)
        state[base + 1] = _gmul(a0, 9) ^ _gmul(a1, 14) ^ _gmul(a2, 11) ^ _gmul(a3, 13)
        state[base + 2] = _gmul(a0, 13) ^ _gmul(a1, 9) ^ _gmul(a2, 14) ^ _gmul(a3, 11)
        state[base + 3] = _gmul(a0, 11) ^ _gmul(a1, 13) ^ _gmul(a2, 9) ^ _gmul(a3, 14)


def _encrypt_block(block: bytes, round_keys: list[list[int]]) -> bytes:
    state = list(block)
    _add_round_key(state, round_keys[0])
    for round_index in range(1, 10):
        _sub_bytes(state)
        _shift_rows(state)
        _mix_columns(state)
        _add_round_key(state, round_keys[round_index])
    _sub_bytes(state)
    _shift_rows(state)
    _add_round_key(state, round_keys[10])
    return bytes(state)


def _decrypt_block(block: bytes, round_keys: list[list[int]]) -> bytes:
    state = list(block)
    _add_round_key(state, round_keys[10])
    for round_index in range(9, 0, -1):
        _inv_shift_rows(state)
        _inv_sub_bytes(state)
        _add_round_key(state, round_keys[round_index])
        _inv_mix_columns(state)
    _inv_shift_rows(state)
    _inv_sub_bytes(state)
    _add_round_key(state, round_keys[0])
    return bytes(state)


def _pkcs7_pad(data: bytes) -> bytes:
    padding = 16 - len(data) % 16
    return data + bytes([padding]) * padding


def _pkcs7_unpad(data: bytes) -> bytes:
    if not data or len(data) % 16 != 0:
        raise ZyCryptoError("密文长度不是 16 的整数倍")
    padding = data[-1]
    if not 1 <= padding <= 16 or data[-padding:] != bytes([padding]) * padding:
        raise ZyCryptoError("PKCS7 填充校验失败")
    return data[:-padding]


class ZyAes:
    """AES-128-ECB/PKCS7 + Base64，key 每次按当天日期生成。"""

    @staticmethod
    def key_for(day: datetime | None = None) -> str:
        return generate_zy_aes_key(day)

    @classmethod
    def encrypt(cls, text: str) -> str:
        round_keys = _aes_expand_key(cls.key_for().encode("utf-8"))
        padded = _pkcs7_pad(text.encode("utf-8"))
        cipher = b"".join(
            _encrypt_block(padded[offset : offset + 16], round_keys)
            for offset in range(0, len(padded), 16)
        )
        return base64.b64encode(cipher).decode("ascii")

    @classmethod
    def decrypt(cls, cipher_base64: str | None) -> str:
        if cipher_base64 is None or not cipher_base64.strip():
            return ""
        try:
            cipher = base64.b64decode(cipher_base64.strip(), validate=True)
            if len(cipher) % 16 != 0:
                raise ZyCryptoError("密文长度不是 16 的整数倍")
            round_keys = _aes_expand_key(cls.key_for().encode("utf-8"))
            plain = b"".join(
                _decrypt_block(cipher[offset : offset + 16], round_keys)
                for offset in range(0, len(cipher), 16)
            )
            return _pkcs7_unpad(plain).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            if isinstance(exc, ZyCryptoError):
                raise
            raise ZyCryptoError(f"密文解密失败：{exc}") from exc

    @classmethod
    def decrypt_json(cls, cipher_base64: str | None) -> dict[str, Any]:
        plain = cls.decrypt(cipher_base64)
        if not plain:
            return {}
        try:
            decoded = json.loads(plain)
        except json.JSONDecodeError as exc:
            raise ZyCryptoError(f"解密结果不是合法 JSON：{exc}") from exc
        return decoded if isinstance(decoded, dict) else {}


# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NoteNode:
    """云笔记节点（type: 0 文件夹 / 1、12 笔记）。"""

    file_id: str
    file_name: str
    node_type: int
    parent_id: str
    raw: dict[str, Any]

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> "NoteNode":
        raw_type = payload.get("type")
        return cls(
            file_id=str(payload.get("fileId", "")),
            file_name=str(payload.get("fileName", "")),
            node_type=int(raw_type) if raw_type is not None else 1,
            parent_id=str(payload.get("parentId", "0")),
            raw=payload,
        )

    @property
    def is_folder(self) -> bool:
        return self.node_type == 0

    @property
    def is_note(self) -> bool:
        return self.node_type in (1, 12)

    @property
    def is_recycle_bin(self) -> bool:
        return self.raw.get("isRecycleBin") is True


@dataclass(frozen=True)
class NoteResource:
    """笔记资源。

    v1.1.0 的 ``ResourceList`` 只有 ``ossImageUrl/pageIndex/resourceType``；
    v1.3.3 起新增 ``id``（笔记原生文件路径）、``md5`` 与 ``pageName``。
    这些新字段全部按可选处理，旧版响应仍然兼容。

    ``resourceType``：2 整页截图 / 0 页内图片 / 1 画板等其它文件。
    """

    oss_image_url: str
    page_index: int
    resource_type: int
    resource_id: str = ""
    md5: str = ""
    page_name: str = ""

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> "NoteResource":
        return cls(
            oss_image_url=str(payload.get("ossImageUrl", "")),
            page_index=int(payload.get("pageIndex") or 0),
            resource_type=int(payload.get("resourceType") or 0),
            resource_id=str(payload.get("id", "")),
            md5=str(payload.get("md5", "")),
            page_name=str(payload.get("pageName", "")),
        )


@dataclass
class RoundStats:
    notes_found: int = 0
    downloaded: int = 0
    deleted: int = 0
    empty: int = 0
    incomplete: int = 0
    failed: int = 0

    def summary(self) -> str:
        return (
            f"发现 {self.notes_found} 篇，下载 {self.downloaded} 篇，"
            f"删除 {self.deleted} 篇，无内容 {self.empty} 篇，"
            f"下载不完整 {self.incomplete} 篇，失败 {self.failed} 篇"
        )


# ---------------------------------------------------------------------------
# 静默时段（UTC+8 21:20–07:50）
# ---------------------------------------------------------------------------


def now_cn() -> datetime:
    return datetime.now(CN_TZ)


def is_quiet_time(moment: datetime | None = None) -> bool:
    moment = moment or now_cn()
    current = moment.timetz().replace(tzinfo=None)
    return current >= QUIET_START or current < QUIET_END


def next_allowed_time(moment: datetime) -> datetime:
    if not is_quiet_time(moment):
        return moment
    current = moment.timetz().replace(tzinfo=None)
    target = moment.replace(
        hour=QUIET_END.hour,
        minute=QUIET_END.minute,
        second=0,
        microsecond=0,
    )
    if current >= QUIET_START:
        target += timedelta(days=1)
    return target


def sleep_until(moment: datetime) -> None:
    """睡到指定时刻；分段 sleep，系统休眠或时钟调整后会重新计算。"""
    while True:
        remaining = (moment - now_cn()).total_seconds()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 3600.0))


class QuietHoursGate:
    """UTC+8 静默时段门禁：21:20–07:50 期间任何 LIVE 请求都先等待。"""

    def __init__(self, enabled: bool = True) -> None:
        self._enabled = enabled
        self._announced_date: str | None = None

    def wait(self) -> None:
        if not self._enabled:
            return
        while True:
            moment = now_cn()
            if not is_quiet_time(moment):
                return
            resume = next_allowed_time(moment)
            key = resume.date().isoformat()
            if self._announced_date != key:
                LOG.info(
                    "静默时段（21:20–07:50 UTC+8），暂停发送请求，等待至 %s",
                    resume.strftime("%Y-%m-%d %H:%M:%S"),
                )
                self._announced_date = key
            sleep_until(resume)


# ---------------------------------------------------------------------------
# 安全防护：离线模式下封死一切网络出口
# ---------------------------------------------------------------------------


def forbid_network() -> None:
    """让本进程内的任何网络连接直接抛错（仅离线模式调用）。"""

    def _blocked(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("离线模式已禁止网络访问；如确需联网请显式使用 --live")

    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]
    socket.getaddrinfo = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# 传输层
# ---------------------------------------------------------------------------


@dataclass
class TransportResponse:
    status: int
    body: bytes


class Transport(Protocol):
    def send(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> TransportResponse:
        ...


class LiveTransport:
    """真实 HTTP 传输层；尽量模拟 Toolbox 的 Dart/Dio 默认行为。

    说明：这只是“尽量接近”，不是完全等价。Python requests 与 Dart
    HttpClient 的 TLS、头部顺序等底层指纹仍然不同。
    """

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        *,
        user_agent: str = TOOLBOX_USER_AGENT,
        quiet_gate: QuietHoursGate | None = None,
    ) -> None:
        try:
            import requests  # 延迟导入：离线模式永远不会加载网络栈
        except ImportError as exc:
            raise ZyApiError(
                "LIVE 模式需要 requests 库，请先执行：pip install requests"
            ) from exc

        self._requests = requests
        # Toolbox 使用连接超时 20s、接收超时 40s。
        self._timeout = (TOOLBOX_CONNECT_TIMEOUT_SECONDS, timeout)
        self._quiet_gate = quiet_gate or QuietHoursGate(enabled=False)

        session = requests.Session()
        # 清掉 requests 默认的 Accept/Connection 等头，只保留 Dart/Dio 会发的头。
        session.headers.clear()
        session.headers.update(
            {
                "user-agent": user_agent,
                "accept-encoding": "gzip",
            }
        )
        session.max_redirects = 5  # Dio 默认 maxRedirects = 5
        adapter = requests.adapters.HTTPAdapter(
            pool_connections=1,
            pool_maxsize=1,
            max_retries=0,
        )
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        self._session = session

    def send(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> TransportResponse:
        self._quiet_gate.wait()
        # Dio 默认没有 CookieManager；清掉可能由响应种下的 Cookie，避免多出 Cookie 头。
        self._session.cookies.clear()
        request_headers = {
            key.lower(): value
            for key, value in (headers or {}).items()
            if value is not None
        }
        try:
            response = self._session.request(
                method,
                url,
                headers=request_headers,
                data=body,
                timeout=self._timeout,
            )
        except self._requests.RequestException as exc:
            raise ZyApiError(f"网络请求失败：{exc}") from exc
        return TransportResponse(response.status_code, response.content)

    def close(self) -> None:
        self._session.close()


class ZyApiError(RuntimeError):
    """接口返回错误、网络错误或数据格式异常。"""


# ---------------------------------------------------------------------------
# 离线假云端（仅演示 / 自测，不产生任何真实请求）
# ---------------------------------------------------------------------------

FALLBACK_DEMO_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@lru_cache(maxsize=1)
def demo_png() -> bytes:
    """离线演示页图片；Pillow 可用时生成一张 600×800 的示例页。"""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return FALLBACK_DEMO_PNG

    image = Image.new("RGB", (600, 800), "#f7f4ec")
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 20, 579, 779], outline="#444444", width=3)
    draw.text((40, 45), "CloudNote demo page", fill="#222222")
    draw.text((40, 75), "Offline sample content", fill="#555555")
    for y in range(130, 760, 50):
        draw.line([40, y, 560, y], fill="#d0cbc0", width=1)
    draw.rectangle([60, 160, 540, 300], outline="#8a7f6a", width=2)
    draw.text((70, 175), "page content area", fill="#6b6252")

    buffer = BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


class OfflineCloud:
    """内存中的假中育云笔记服务，完整模拟查询 / 下载 / 两步删除。"""

    def __init__(self) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._nodes: dict[str, dict[str, Any]] = {
            "folder-update": self._node(
                "folder-update", "update", 0, "0", now
            ),
            "folder-other": self._node(
                "folder-other", "其它资料", 0, "0", now
            ),
            "note-alpha": self._node(
                "note-alpha", "数学错题整理", 12, "folder-update", now
            ),
            "note-beta": self._node(
                "note-beta", "空白笔记", 12, "folder-update", now
            ),
            "note-gamma": self._node(
                "note-gamma", "不在 update 内", 12, "folder-other", now
            ),
        }
        note_root = (
            "/storage/emulated/0/Android/data/com.friday.cloudsnote/"
            "userNote/30875/note/note-alpha"
        )
        version = "1794379736028"
        page_a = "0dafcde3-1111-4a2b-9c3d-000000000001"
        page_b = "1bce4567-2222-4a2b-9c3d-000000000002"
        self.requested_urls: list[str] = []
        self._resources: dict[str, list[dict[str, Any]]] = {
            "note-alpha": [
                {
                    "id": f"{note_root}/{version}/{page_a}/screenshot.png",
                    "md5": "D41D8CD98F00B204E9800998ECF8427E",
                    "pageName": f"{note_root}/{version}",
                    "pageIndex": 0,
                    "resourceType": 2,
                    "ossImageUrl": "demo/alpha/page-1.png",
                },
                {
                    "id": f"{note_root}/{version}/{page_b}/screenshot.png",
                    "md5": "D41D8CD98F00B204E9800998ECF8427E",
                    "pageName": f"{note_root}/{version}",
                    "pageIndex": 1,
                    "resourceType": 2,
                    "ossImageUrl": "demo/alpha/page-2.png",
                },
                {
                    "id": f"{note_root}/{version}/{page_a}/snapshot.bin",
                    "md5": "D41D8CD98F00B204E9800998ECF8427E",
                    "pageName": f"{note_root}/{version}",
                    "pageIndex": 0,
                    "resourceType": 1,
                    "ossImageUrl": "demo/alpha/snapshot.bin",
                },
                {
                    "id": f"{note_root}/{version}/page_mdb/data.mdb",
                    "md5": "D41D8CD98F00B204E9800998ECF8427E",
                    "pageName": f"{note_root}/{version}",
                    "pageIndex": 0,
                    "resourceType": 1,
                    "ossImageUrl": "demo/alpha/data.mdb",
                },
                # 旧版响应没有 id，用于验证扁平命名回退。
                {
                    "pageIndex": 0,
                    "resourceType": 0,
                    "ossImageUrl": "demo/alpha/extra-1.png",
                },
            ],
            "note-beta": [],
        }

    @staticmethod
    def _node(file_id: str, name: str, node_type: int, parent_id: str, now: str) -> dict[str, Any]:
        return {
            "fileId": file_id,
            "fileName": name,
            "parentId": parent_id,
            "type": node_type,
            "fileUrl": "",
            "version": 1,
            "shared": False,
            "isRecycleBin": False,
            "expirationTimeStamp": 0,
            "createTime": now,
            "updateTime": now,
        }

    # -- 供 OfflineTransport 调用 -------------------------------------------------

    def handle(self, method: str, url: str, body: str | bytes | None) -> TransportResponse:
        self.requested_urls.append(url)
        if url.startswith(OSS_BASE):
            return TransportResponse(200, demo_png())

        path = urlsplit(url).path
        if path.endswith("/Notes/GetAll"):
            return self._encrypted_data({"noteList": self._all_nodes()})
        if path.endswith("/Notes/GetByParentId"):
            params = self._parse_query(url)
            return self._encrypted_data(
                {"noteList": self._children(params.get("parentid", ""))}
            )
        if path.endswith("/Resources/GetByFileId"):
            params = self._parse_query(url)
            file_id = params.get("fileId", "")
            return self._encrypted_data({"resourceList": self._resources.get(file_id, [])})
        if path.endswith("/Notes/MoveToRecycleBin"):
            for file_id in self._parse_ids(body):
                if file_id in self._nodes:
                    self._nodes[file_id]["isRecycleBin"] = True
                    LOG.info("[离线] 已模拟移入回收站：%s", file_id)
            return self._ok()
        if path.endswith("/Notes/Delete"):
            for file_id in self._parse_ids(body):
                self._nodes.pop(file_id, None)
                self._resources.pop(file_id, None)
                LOG.info("[离线] 已模拟彻底删除：%s", file_id)
            return self._ok()

        return self._json_response(code=404, msg=f"离线演示未实现：{path}")

    # -- 内部工具 ----------------------------------------------------------------

    def _all_nodes(self) -> list[dict[str, Any]]:
        return [dict(node) for node in self._nodes.values()]

    def _children(self, parent_id: str) -> list[dict[str, Any]]:
        return [
            dict(node)
            for node in self._nodes.values()
            if str(node.get("parentId")) == parent_id
        ]

    @staticmethod
    def _parse_query(url: str) -> dict[str, str]:
        cipher = url.partition("?")[2]
        plain = ZyAes.decrypt(cipher)
        result: dict[str, str] = {}
        for part in plain.split("&"):
            key, separator, value = part.partition("=")
            if separator:
                result[key] = value
        return result

    @staticmethod
    def _parse_ids(body: str | bytes | None) -> list[str]:
        if isinstance(body, bytes):
            body = body.decode("utf-8")
        if not body:
            return []
        try:
            values = json.loads(ZyAes.decrypt(body))
        except (ZyCryptoError, json.JSONDecodeError):
            return []
        return [str(value) for value in values] if isinstance(values, list) else []

    @staticmethod
    def _encrypted_data(payload: dict[str, Any]) -> TransportResponse:
        cipher = ZyAes.encrypt(json.dumps(payload, ensure_ascii=False))
        return TransportResponse(
            200,
            json.dumps({"code": 0, "msg": "", "data": cipher}, ensure_ascii=False).encode("utf-8"),
        )

    @staticmethod
    def _ok() -> TransportResponse:
        return TransportResponse(
            200,
            json.dumps({"code": 0, "msg": "ok", "data": None}).encode("utf-8"),
        )

    @staticmethod
    def _json_response(code: int, msg: str = "") -> TransportResponse:
        return TransportResponse(
            200,
            json.dumps({"code": code, "msg": msg, "data": None}, ensure_ascii=False).encode("utf-8"),
        )


class OfflineTransport:
    """把请求交给内存假云端处理。"""

    def __init__(self, cloud: OfflineCloud) -> None:
        self._cloud = cloud

    def send(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> TransportResponse:
        return self._cloud.handle(method, url, body)


# ---------------------------------------------------------------------------
# 云笔记 API 客户端
# ---------------------------------------------------------------------------


class ZyNoteApi:
    """只封装本脚本用到的云笔记接口。"""

    def __init__(self, base_url: str, token: str, transport: Transport) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._transport = transport

    # -- 查询 ------------------------------------------------------------------

    def get_all_nodes(self) -> list[NoteNode]:
        payload = self._request_json("GET", "/CloudNotes/api/Notes/GetAll")
        decoded = self._decode_data(payload, "全量节点")
        return self._parse_nodes(decoded)

    def get_children(self, parent_id: str) -> list[NoteNode]:
        """列出某文件夹下的直接子节点（笔记与子文件夹，已过滤回收站）。"""
        cipher = ZyAes.encrypt(f"parentid={parent_id}&isNoteNode=true")
        payload = self._request_json(
            "GET", f"/CloudNotes/api/Notes/GetByParentId?{cipher}"
        )
        decoded = self._decode_data(payload, "子节点列表")
        return [node for node in self._parse_nodes(decoded) if not node.is_recycle_bin]

    def get_resources(self, file_id: str) -> list[NoteResource]:
        cipher = ZyAes.encrypt(f"fileId={file_id}")
        payload = self._request_json(
            "GET", f"/CloudNotes/api/Resources/GetByFileId?{cipher}"
        )
        decoded = self._decode_data(payload, "笔记资源")
        raw_list = decoded.get("resourceList")
        if not isinstance(raw_list, list):
            return []
        return [
            NoteResource.from_json(item)
            for item in raw_list
            if isinstance(item, dict)
        ]

    # -- 删除 ------------------------------------------------------------------

    def move_to_recycle_bin(self, file_ids: list[str]) -> None:
        self._mutate("MoveToRecycleBin", file_ids)

    def delete_permanently(self, file_ids: list[str]) -> None:
        self._mutate("Delete", file_ids)

    # -- 资源下载 --------------------------------------------------------------

    def download(self, url: str) -> bytes:
        response = self._transport.send("GET", url)
        if response.status >= 400:
            raise ZyApiError(f"资源下载失败（HTTP {response.status}）：{url}")
        if not response.body:
            raise ZyApiError(f"资源内容为空：{url}")
        return response.body

    # -- 内部实现 --------------------------------------------------------------

    def _mutate(self, endpoint: str, file_ids: list[str]) -> None:
        body = ZyAes.encrypt(
            json.dumps(file_ids, ensure_ascii=False, separators=(",", ":"))
        )
        self._request_json("POST", f"/CloudNotes/api/Notes/{endpoint}", body=body)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        body: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        response = self._transport.send(
            method,
            f"{self._base_url}{path}",
            headers=headers,
            body=body,
        )
        if response.status >= 400:
            raise ZyApiError(f"接口请求失败（HTTP {response.status}）：{urlsplit(path).path}")
        try:
            payload = json.loads(response.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ZyApiError(f"接口返回不是合法 JSON：{exc}") from exc
        if not isinstance(payload, dict):
            raise ZyApiError("接口返回格式异常")
        self._ensure_ok(payload)
        return payload

    @staticmethod
    def _ensure_ok(payload: dict[str, Any]) -> None:
        code = payload.get("code")
        if code is None:
            return
        try:
            is_ok = int(code) == 0
        except (TypeError, ValueError):
            is_ok = str(code) == "0"
        if not is_ok:
            raise ZyApiError(f"云笔记接口错误：{payload.get('msg') or code}")

    @staticmethod
    def _decode_data(payload: dict[str, Any], action: str) -> dict[str, Any]:
        data = payload.get("data")
        if isinstance(data, dict):
            return data
        if not isinstance(data, str) or not data.strip():
            raise ZyApiError(f"{action}未返回密文数据")
        return ZyAes.decrypt_json(data)

    @staticmethod
    def _parse_nodes(decoded: dict[str, Any]) -> list[NoteNode]:
        raw_list = decoded.get("noteList")
        if not isinstance(raw_list, list):
            return []
        return [
            NoteNode.from_json(item)
            for item in raw_list
            if isinstance(item, dict)
        ]


# ---------------------------------------------------------------------------
# 下载与删除流程
# ---------------------------------------------------------------------------

WINDOWS_INVALID_CHARS = set('<>:"/\\|?*')


def safe_filename(name: str, fallback: str, limit: int = 60) -> str:
    """去掉 Windows 不允许的字符，避免非法文件名。"""
    cleaned = "".join(
        "_" if char in WINDOWS_INVALID_CHARS or ord(char) < 32 else char
        for char in name
    ).strip().rstrip(".")
    return (cleaned or fallback)[:limit]


def absolute_resource_url(raw_url: str) -> str:
    raw_url = (raw_url or "").strip()
    if not raw_url:
        return ""
    if raw_url.startswith(("http://", "https://")):
        return raw_url
    return f"{OSS_BASE}{raw_url.lstrip('/')}"


def resource_relative_path(resource_id: str, note_file_id: str) -> str:
    """从 v1.3.3 的 ``resource.id`` 提取 ``note/<fileId>/`` 之后的相对路径。

    典型 id：
    ``/storage/emulated/0/.../userNote/30875/note/<fileId>/<version>/<page>/screenshot.png``

    返回 ``<version>/<page>/screenshot.png``；如果 id 缺失、找不到该笔记，
    或包含 ``..``、盘符等不安全片段，则返回空串，由调用方回退到扁平命名。
    """
    normalized = (resource_id or "").replace("\\", "/").strip()
    if not normalized:
        return ""

    parts = [part for part in normalized.split("/") if part]
    if any(part in (".", "..") or ":" in part for part in parts):
        return ""

    for index in range(len(parts) - 1):
        if parts[index] != "note" or parts[index + 1] != note_file_id:
            continue
        tail = parts[index + 2 :]
        if not tail:
            return ""
        return "/".join(
            safe_filename(part, fallback="_", limit=80) for part in tail
        )
    return ""


def ensure_pdf_dependency() -> None:
    """PDF 模式依赖 Pillow；在发起任何请求前给出明确提示。"""
    try:
        from PIL import Image, ImageOps  # noqa: F401
    except ImportError as exc:
        raise SystemExit(
            "PDF 输出需要 Pillow：请先执行 python -m pip install Pillow"
        ) from exc


def build_note_pdf(pages: list[bytes], pdf_path: Path, note: NoteNode) -> int:
    """把整页截图按 A4 竖版居中排版，合并为一个 PDF，返回页数。"""
    from PIL import Image, ImageOps

    if not pages:
        raise ValueError("没有可写入 PDF 的页面")

    resampling = getattr(Image, "Resampling", Image).LANCZOS
    max_width = PDF_PAGE_SIZE[0] - PDF_PAGE_MARGIN * 2
    max_height = PDF_PAGE_SIZE[1] - PDF_PAGE_MARGIN * 2
    canvases: list[Any] = []
    try:
        for data in pages:
            with Image.open(BytesIO(data)) as source:
                image = ImageOps.exif_transpose(source)
                has_alpha = image.mode in ("RGBA", "LA") or (
                    image.mode == "P" and "transparency" in image.info
                )
                image = image.convert("RGBA" if has_alpha else "RGB")
                image.thumbnail((max_width, max_height), resampling)

                canvas = Image.new("RGB", PDF_PAGE_SIZE, "white")
                left = (PDF_PAGE_SIZE[0] - image.width) // 2
                top = (PDF_PAGE_SIZE[1] - image.height) // 2
                if has_alpha:
                    canvas.paste(image, (left, top), image)
                else:
                    canvas.paste(image, (left, top))
                canvases.append(canvas)

        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        canvases[0].save(
            pdf_path,
            "PDF",
            save_all=True,
            append_images=canvases[1:],
            resolution=PDF_PAGE_DPI,
            quality=90,
            title=f"CloudNote {note.file_id[:8]}",
            subject=f"fileId={note.file_id}",
            creator="cloudnote_sync.py",
            producer="cloudnote_sync.py",
        )
        return len(canvases)
    finally:
        for canvas in canvases:
            canvas.close()


def is_valid_pdf(path: Path) -> bool:
    try:
        if path.stat().st_size < 100:
            return False
        with path.open("rb") as handle:
            return handle.read(5) == b"%PDF-"
    except OSError:
        return False


def resource_sync_priority(resource: NoteResource) -> int:
    """与 Toolbox ``noteResourceSyncPriority`` 一致的下载顺序。"""
    name = resource.resource_id or urlsplit(
        absolute_resource_url(resource.oss_image_url)
    ).path
    name = name.replace("\\", "/").lower()
    if name.endswith("/screenshot.png"):
        return 0
    if name.endswith("/snapshot.bin"):
        return 1
    if name.endswith("/page_mdb/data.mdb"):
        return 2
    if name.endswith("/page_mdb/lock.mdb"):
        return 3
    if "/res/image/" in name:
        return 4
    return 5


def sort_resources_for_sync(resources: list[NoteResource]) -> list[NoteResource]:
    indexed = list(enumerate(resources))
    indexed.sort(
        key=lambda item: (
            resource_sync_priority(item[1]),
            item[1].page_index,
            item[0],
        )
    )
    return [resource for _, resource in indexed]


class NoteArchiver:
    """负责「保存笔记 → 校验完整性 → 云端两步删除」。"""

    def __init__(
        self,
        api: ZyNoteApi,
        download_root: Path,
        delay_range: tuple[float, float],
        full_download: bool,
    ) -> None:
        self._api = api
        self._download_root = download_root
        self._delay_range = delay_range
        self._full_download = full_download

    def pause(self, reason: str) -> None:
        """发现笔记后的操作间隔：随机 1~5 秒。"""
        low, high = self._delay_range
        if high <= 0:
            return
        seconds = random.uniform(low, max(low, high))
        LOG.info("随机等待 %.1fs（%s）", seconds, reason)
        time.sleep(seconds)

    def archive_and_delete(self, note: NoteNode, folder_name: str) -> str:
        """按 Toolbox 顺序下载全部资源并生成 PDF；可选保存原始文件。"""
        self.pause("读取笔记资源清单")
        resources = self._api.get_resources(note.file_id)
        if not resources:
            LOG.info("笔记「%s」没有内容，保留云端不删除", note.file_name)
            return "empty"

        ordered = sort_resources_for_sync(resources)
        screenshots = [
            resource
            for resource in ordered
            if resource.resource_type == 2
            and absolute_resource_url(resource.oss_image_url)
        ]
        if not screenshots:
            LOG.warning(
                "笔记「%s」没有整页截图，无法生成完整 PDF，保留云端不删除",
                note.file_name,
            )
            return "incomplete"

        shot_by_page: dict[int, NoteResource] = {}
        for resource in screenshots:
            shot_by_page.setdefault(resource.page_index, resource)

        expected_pages = {
            resource.page_index for resource in resources if resource.page_index >= 0
        }
        missing_pages = sorted(expected_pages - set(shot_by_page))
        if missing_pages:
            LOG.warning(
                "笔记「%s」缺少第 %s 页的整页截图，未生成 PDF，保留云端不删除",
                note.file_name,
                "、".join(str(page + 1) for page in missing_pages),
            )
            return "incomplete"

        target_dir: Path | None = None
        if self._full_download:
            target_dir = self._make_target_dir(note)
            target_dir.mkdir(parents=True, exist_ok=True)
            pdf_path = target_dir / "note.pdf"
            LOG.info(
                "笔记「%s」保存到 %s（PDF + 原始资源）",
                note.file_name,
                target_dir,
            )
        else:
            pdf_path = self._make_pdf_path(note)
            LOG.info("笔记「%s」开始下载资源（仅保存 PDF）", note.file_name)

        manifest_resources: list[dict[str, Any]] = []
        used_paths: set[str] = set()
        page_bytes: dict[int, bytes] = {}
        all_resources_ok = True

        for index, resource in enumerate(ordered, start=1):
            url = absolute_resource_url(resource.oss_image_url)
            entry: dict[str, Any] = {
                "id": resource.resource_id,
                "md5": resource.md5,
                "pageName": resource.page_name,
                "pageIndex": resource.page_index,
                "resourceType": resource.resource_type,
                "ossImageUrl": resource.oss_image_url,
                "url": url,
            }
            if not url:
                all_resources_ok = False
                entry["error"] = "资源地址为空"
                manifest_resources.append(entry)
                continue

            self.pause(
                f"下载资源 {index}/{len(ordered)}（{self._resource_label(resource)}）"
            )
            try:
                content = self._api.download(url)
            except Exception as exc:
                all_resources_ok = False
                entry["error"] = str(exc)
                LOG.warning("资源下载失败：%s（%s）", url, exc)
                manifest_resources.append(entry)
                continue

            if target_dir is not None:
                saved_as = self._unique_saved_as(
                    self._saved_as_for(note, resource, index),
                    used_paths,
                )
                target_file = target_dir / Path(saved_as)
                target_file.parent.mkdir(parents=True, exist_ok=True)
                target_file.write_bytes(content)
                entry["savedAs"] = saved_as
                entry["bytes"] = len(content)
                LOG.info("  已保存 %s（%d 字节）", saved_as, len(content))
            elif resource.resource_type == 2:
                LOG.info(
                    "  已下载第 %d 页截图（%d 字节）",
                    resource.page_index + 1,
                    len(content),
                )

            manifest_resources.append(entry)
            if resource.resource_type == 2:
                page_bytes.setdefault(resource.page_index, content)

        missing_page_bytes = [
            page for page in sorted(shot_by_page) if page not in page_bytes
        ]
        if missing_page_bytes:
            LOG.warning(
                "笔记「%s」有整页截图下载失败，未生成 PDF，保留云端不删除",
                note.file_name,
            )
            return "incomplete"

        try:
            page_count = build_note_pdf(
                [page_bytes[page] for page in sorted(shot_by_page)],
                pdf_path,
                note,
            )
        except Exception as exc:
            LOG.warning("笔记「%s」生成 PDF 失败：%s", note.file_name, exc)
            pdf_path.unlink(missing_ok=True)
            return "incomplete"

        if not is_valid_pdf(pdf_path):
            LOG.warning(
                "笔记「%s」生成的 PDF 校验失败，保留云端不删除",
                note.file_name,
            )
            pdf_path.unlink(missing_ok=True)
            return "incomplete"

        LOG.info(
            "已生成 PDF %s（%d 页，%d 字节）",
            pdf_path,
            page_count,
            pdf_path.stat().st_size,
        )

        if target_dir is not None:
            manifest = {
                "note": note.raw,
                "updateFolder": folder_name,
                "archivedAt": datetime.now().astimezone().isoformat(
                    timespec="seconds"
                ),
                "resourceCount": len(resources),
                "downloadedCount": sum(
                    1 for item in manifest_resources if "savedAs" in item
                ),
                "complete": all_resources_ok,
                "pdf": pdf_path.name,
                "pdfPages": page_count,
                "pdfBytes": pdf_path.stat().st_size,
                "resources": manifest_resources,
            }
            self._write_manifest(target_dir, manifest)
            if not all_resources_ok:
                LOG.warning(
                    "笔记「%s」原始资源下载不完整，PDF 已保存，本轮不删除云端副本",
                    note.file_name,
                )
                return "partial"
        elif not all_resources_ok:
            LOG.warning(
                "笔记「%s」部分非截图资源下载失败；PDF 已完整，本轮仍按 PDF 备份删除",
                note.file_name,
            )

        self.pause("把笔记移入回收站")
        self._api.move_to_recycle_bin([note.file_id])

        self.pause("从回收站彻底删除笔记")
        self._api.delete_permanently([note.file_id])

        LOG.info(
            "已生成 PDF 并删除云端笔记「%s」（%s）", note.file_name, note.file_id
        )
        return "deleted"

    def _resource_label(self, resource: NoteResource) -> str:
        name = (
            resource.resource_id.replace("\\", "/").rstrip("/").split("/")[-1]
            or Path(urlsplit(absolute_resource_url(resource.oss_image_url)).path).name
            or "resource"
        )
        if resource.page_index >= 0:
            return f"第 {resource.page_index + 1} 页 {name}"
        return name

    # -- 内部工具 --------------------------------------------------------------

    def _make_target_dir(self, note: NoteNode) -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        readable = safe_filename(note.file_name, fallback="note", limit=48)
        short_id = safe_filename(note.file_id, fallback="id", limit=8)
        candidate = self._download_root / f"{stamp}_{readable}_{short_id}"
        counter = 2
        while candidate.exists():
            candidate = self._download_root / f"{stamp}_{readable}_{short_id}_{counter}"
            counter += 1
        return candidate

    def _make_pdf_path(self, note: NoteNode) -> Path:
        self._download_root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        readable = safe_filename(note.file_name, fallback="note", limit=60)
        short_id = safe_filename(note.file_id, fallback="id", limit=8)
        candidate = self._download_root / f"{stamp}_{readable}_{short_id}.pdf"
        counter = 2
        while candidate.exists():
            candidate = (
                self._download_root
                / f"{stamp}_{readable}_{short_id}_{counter}.pdf"
            )
            counter += 1
        return candidate

    def _saved_as_for(
        self,
        note: NoteNode,
        resource: NoteResource,
        index: int,
    ) -> str:
        """优先按 v1.3.3 的原生目录结构保存，旧响应则扁平命名。"""
        relative = resource_relative_path(resource.resource_id, note.file_id)
        if relative:
            return f"files/{relative}"
        return f"files/{self._resource_filename(resource, index)}"

    @staticmethod
    def _unique_saved_as(base: str, used: set[str]) -> str:
        if base not in used:
            used.add(base)
            return base
        path = Path(base)
        counter = 2
        while True:
            candidate = (
                path.parent / f"{path.stem}_{counter}{path.suffix}"
            ).as_posix()
            if candidate not in used:
                used.add(candidate)
                return candidate
            counter += 1

    def _resource_filename(
        self,
        resource: NoteResource,
        index: int,
    ) -> str:
        url_path = urlsplit(absolute_resource_url(resource.oss_image_url)).path
        raw_name = Path(url_path).name or f"resource_{index:03d}.bin"
        stem, suffix = os.path.splitext(raw_name)
        if not suffix:
            suffix = ".bin"
        prefix = f"p{resource.page_index + 1:03d}_t{resource.resource_type}_"
        base = safe_filename(f"{prefix}{stem}", fallback=f"resource_{index:03d}")
        return f"{base}{suffix}"

    @staticmethod
    def _write_manifest(target_dir: Path, manifest: dict[str, Any]) -> None:
        manifest_path = target_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


# ---------------------------------------------------------------------------
# 单轮流程与定时循环
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Settings:
    live: bool
    once: bool
    min_interval: float
    max_interval: float
    folder_name: str
    download_dir: Path
    full_download: bool
    api_base_url: str
    token: str
    user_agent: str
    min_delay: float
    max_delay: float
    timeout: float


def find_update_folder(nodes: list[NoteNode], folder_name: str) -> NoteNode:
    """按名称查找 update 文件夹；优先根目录下的那个。"""
    wanted = folder_name.strip().casefold()
    candidates = [
        node
        for node in nodes
        if node.is_folder
        and not node.is_recycle_bin
        and node.file_name.strip().casefold() == wanted
    ]
    if not candidates:
        raise ZyApiError(f"未找到名为「{folder_name}」的云笔记文件夹")

    root_candidates = [
        node for node in candidates if node.parent_id in ("", "0")
    ]
    chosen = (root_candidates or candidates)[0]
    if len(candidates) > 1:
        LOG.warning(
            "发现 %d 个「%s」文件夹，本轮使用 fileId=%s 的那个",
            len(candidates),
            folder_name,
            chosen.file_id,
        )
    return chosen


def run_once(settings: Settings, transport: Transport) -> RoundStats:
    api = ZyNoteApi(settings.api_base_url, settings.token, transport)

    all_nodes = api.get_all_nodes()
    folder = find_update_folder(all_nodes, settings.folder_name)
    LOG.info("找到「%s」文件夹：fileId=%s", folder.file_name, folder.file_id)

    children = api.get_children(folder.file_id)
    notes = [node for node in children if node.is_note]
    ignored_folders = [node for node in children if node.is_folder]
    if ignored_folders:
        LOG.info(
            "忽略 %d 个子文件夹（本脚本只处理直接子笔记，不递归）：%s",
            len(ignored_folders),
            "、".join(node.file_name or node.file_id for node in ignored_folders),
        )

    stats = RoundStats(notes_found=len(notes))
    if not notes:
        LOG.info("「%s」下没有待处理笔记", folder.file_name)
        return stats

    LOG.info("发现 %d 篇笔记，开始逐篇处理", len(notes))
    archiver = NoteArchiver(
        api,
        settings.download_dir,
        (settings.min_delay, settings.max_delay),
        settings.full_download,
    )

    for note in notes:
        LOG.info("处理笔记：%s（%s）", note.file_name or "(未命名)", note.file_id)
        try:
            outcome = archiver.archive_and_delete(note, folder.file_name)
        except Exception as exc:
            stats.failed += 1
            LOG.error("处理笔记「%s」失败：%s", note.file_name, exc)
            LOG.debug("异常详情", exc_info=True)
            continue

        if outcome == "deleted":
            stats.downloaded += 1
            stats.deleted += 1
        elif outcome == "empty":
            stats.empty += 1
        elif outcome == "incomplete":
            stats.incomplete += 1
        elif outcome == "partial":
            stats.downloaded += 1
            stats.incomplete += 1

    return stats


def run_forever(settings: Settings, transport: Transport) -> None:
    LOG.info(
        "进入随机轮询：间隔 %.0f~%.0f 秒（%.0f~%.0f 分钟），"
        "静默时段 21:20–07:50（UTC+8）",
        settings.min_interval,
        settings.max_interval,
        settings.min_interval / 60,
        settings.max_interval / 60,
    )
    while True:
        if settings.live and is_quiet_time():
            resume = next_allowed_time(now_cn()) + timedelta(
                seconds=random.uniform(0, 300)
            )
            LOG.info(
                "当前处于静默时段，跳过请求，下一轮约 %s",
                resume.strftime("%Y-%m-%d %H:%M:%S"),
            )
            sleep_until(resume)

        started = time.monotonic()
        try:
            stats = run_once(settings, transport)
            LOG.info("本轮结束：%s", stats.summary())
        except ZyApiError as exc:
            LOG.error("本轮失败：%s", exc)
        except Exception as exc:  # 守护进程不应因单轮异常退出
            LOG.error("本轮异常：%s", exc, exc_info=True)

        elapsed = time.monotonic() - started
        delay = random.uniform(settings.min_interval, settings.max_interval)
        wait_seconds = max(0.0, delay - elapsed)
        next_run = now_cn() + timedelta(seconds=wait_seconds)
        if settings.live and is_quiet_time(next_run):
            # 睡前最后一轮如果恰好落入静默时段，顺延到 07:50 之后再随机几秒。
            next_run = next_allowed_time(next_run) + timedelta(
                seconds=random.uniform(0, 300)
            )
        LOG.info(
            "本轮随机间隔 %.0f 秒（处理 %.0f 秒，等待 %.0f 秒），下一次约 %s",
            delay,
            elapsed,
            wait_seconds,
            next_run.strftime("%Y-%m-%d %H:%M:%S"),
        )
        sleep_until(next_run)


# ---------------------------------------------------------------------------
# 命令行入口
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="中育云笔记 /update 目录定时搬运（默认离线演示；默认每篇保存为 PDF）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  python cloudnote_sync.py\n"
            "  python cloudnote_sync.py --once\n"
            "  python cloudnote_sync.py --live --once -token <TOKEN>\n"
            "  python cloudnote_sync.py --live --once -token <TOKEN> --full-download\n"
            "  python cloudnote_sync.py --live --once -token <TOKEN> \\\n"
            "      --api-base-url http://其它学校.api.zykj.org\n"
        ),
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="真正请求中育平台；不加该参数时只运行离线演示且封死网络",
    )
    parser.add_argument("--once", action="store_true", help="只执行一轮后退出")
    parser.add_argument(
        "--min-interval",
        type=float,
        default=DEFAULT_MIN_INTERVAL,
        help=f"两轮之间随机间隔下限（秒，默认 {DEFAULT_MIN_INTERVAL:.0f}）",
    )
    parser.add_argument(
        "--max-interval",
        type=float,
        default=DEFAULT_MAX_INTERVAL,
        help=f"两轮之间随机间隔上限（秒，默认 {DEFAULT_MAX_INTERVAL:.0f}）",
    )
    parser.add_argument(
        "--folder",
        default=DEFAULT_FOLDER_NAME,
        help=f"要清空的云端文件夹名（默认 {DEFAULT_FOLDER_NAME}）",
    )
    parser.add_argument(
        "--download-dir",
        type=Path,
        default=Path(DEFAULT_DOWNLOAD_DIR),
        help=f"本地保存目录（默认 ./{DEFAULT_DOWNLOAD_DIR}）",
    )
    parser.add_argument(
        "--full-download",
        action="store_true",
        help=(
            "在生成 PDF 的同时保存 snapshot.bin、data.mdb、res/image 等"
            "全部原始资源（默认只保存 PDF）"
        ),
    )
    parser.add_argument(
        "--api-base-url",
        default=None,
        help=(
            "学校 API 根地址；默认直接使用 Toolbox 默认地址 "
            f"{DEFAULT_API_BASE_URL}，也可用 ZY_API_BASE_URL 覆盖"
        ),
    )
    parser.add_argument(
        "-token",
        "--token",
        dest="token",
        default=None,
        metavar="TOKEN",
        help="自定义访问令牌；优先于环境变量 ZY_ACCESS_TOKEN（推荐运行时用 -token）",
    )
    parser.add_argument(
        "--min-delay",
        type=float,
        default=None,
        help=f"发现笔记后每次操作前的随机延时下限（默认 {DEFAULT_MIN_DELAY:.0f} 秒）",
    )
    parser.add_argument(
        "--max-delay",
        type=float,
        default=None,
        help=f"随机延时上限（默认 {DEFAULT_MAX_DELAY:.0f} 秒；自测可设为 0）",
    )
    parser.add_argument(
        "--user-agent",
        default=TOOLBOX_USER_AGENT,
        metavar="UA",
        help=(
            "模拟的 User-Agent（默认 "
            f"{TOOLBOX_USER_AGENT}，与 Toolbox 的 Dart/Dio 尽量一致）"
        ),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=(
            f"HTTP 读取超时秒数（默认 {DEFAULT_TIMEOUT_SECONDS:.0f}；"
            f"连接超时固定 {TOOLBOX_CONNECT_TIMEOUT_SECONDS:.0f} 秒）"
        ),
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="同时把日志写入该文件",
    )
    parser.add_argument("--verbose", action="store_true", help="输出调试日志")
    return parser


def parse_settings(argv: list[str] | None = None) -> Settings:
    parser = build_parser()
    args = parser.parse_args(argv)

    min_delay = DEFAULT_MIN_DELAY if args.min_delay is None else args.min_delay
    max_delay = DEFAULT_MAX_DELAY if args.max_delay is None else args.max_delay
    if min_delay < 0:
        parser.error("--min-delay 不能小于 0")
    if max_delay < min_delay:
        parser.error("--max-delay 不能小于 --min-delay")
    if args.min_interval <= 0:
        parser.error("--min-interval 必须大于 0")
    if args.max_interval < args.min_interval:
        parser.error("--max-interval 不能小于 --min-interval")
    if args.timeout <= 0:
        parser.error("--timeout 必须大于 0")

    token = (
        args.token if args.token is not None else os.environ.get("ZY_ACCESS_TOKEN", "")
    ).strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    base_url = (
        args.api_base_url
        or os.environ.get("ZY_API_BASE_URL")
        or DEFAULT_API_BASE_URL
    ).strip()

    if args.live and not token:
        parser.error(
            "LIVE 模式需要令牌：请传 -token（或 --token），也可设置环境变量 ZY_ACCESS_TOKEN"
        )

    return Settings(
        live=args.live,
        once=args.once,
        min_interval=args.min_interval,
        max_interval=args.max_interval,
        folder_name=args.folder.strip() or DEFAULT_FOLDER_NAME,
        download_dir=args.download_dir.expanduser().resolve(),
        full_download=args.full_download,
        api_base_url=base_url.rstrip("/"),
        token=token,
        user_agent=args.user_agent.strip() or TOOLBOX_USER_AGENT,
        min_delay=min_delay,
        max_delay=max_delay,
        timeout=args.timeout,
    )


def configure_logging(verbose: bool, log_file: Path | None) -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
        force=True,
    )


def main(argv: list[str] | None = None) -> int:
    # argparse 的参数错误会直接退出，这里先单独解析一次用于日志配置。
    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--verbose", action="store_true")
    pre_parser.add_argument("--log-file", type=Path, default=None)
    pre_args, _ = pre_parser.parse_known_args(argv)
    configure_logging(pre_args.verbose, pre_args.log_file)

    settings = parse_settings(argv)
    ensure_pdf_dependency()
    LOG.info(
        "下载格式：PDF%s",
        " + 原始资源（--full-download）" if settings.full_download else "（仅 PDF）",
    )
    LOG.info("静默时段：21:20–07:50（UTC+8），期间不发送任何请求")

    if settings.live and settings.once and is_quiet_time():
        LOG.info("当前处于静默时段，跳过本轮（未发送任何请求）")
        return 0

    if settings.live:
        LOG.info("模式：LIVE（会真实请求中育平台）")
        LOG.info(
            "接口地址：%s%s",
            settings.api_base_url,
            "（Toolbox 默认地址）"
            if settings.api_base_url == DEFAULT_API_BASE_URL
            else "",
        )
        LOG.info("User-Agent：%s", settings.user_agent)
        transport: Transport = LiveTransport(
            timeout=settings.timeout,
            user_agent=settings.user_agent,
            quiet_gate=QuietHoursGate(enabled=True),
        )
    else:
        forbid_network()
        LOG.info("模式：OFFLINE（离线演示，本进程禁止一切网络访问）")
        transport = OfflineTransport(OfflineCloud())

    LOG.info("目标文件夹：%s；本地目录：%s", settings.folder_name, settings.download_dir)
    LOG.info(
        "操作随机延时：%.1f~%.1f 秒；轮询间隔：%.0f~%.0f 秒随机",
        settings.min_delay,
        settings.max_delay,
        settings.min_interval,
        settings.max_interval,
    )

    try:
        if settings.once:
            stats = run_once(settings, transport)
            LOG.info("运行结束：%s", stats.summary())
        else:
            run_forever(settings, transport)
    except KeyboardInterrupt:
        LOG.info("收到中断信号，已退出")
        return 130
    except ZyApiError as exc:
        LOG.error("执行失败：%s", exc)
        return 1
    finally:
        close = getattr(transport, "close", None)
        if callable(close):
            close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
