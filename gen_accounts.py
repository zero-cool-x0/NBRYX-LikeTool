# -*- coding: utf-8 -*-
"""
NB.RYX Like Tool — Garena guest account generator (compact).
Creates real guest accounts (register -> token grant -> MajorRegister ->
MajorLogin -> ChooseRegion) and appends them to data/account_<region>.txt
as UID:PASSWORD lines, which app.py's load_accounts() reads.

Pacing: registrations are sequential with a gap; on Garena 429 the run stops
and reports the cooldown instead of hammering. No proxies, no bypass tricks.
"""
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import string
import time
import unicodedata
import uuid
from datetime import datetime, timezone

import requests
import urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

API_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
APP_ID = 100067
AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
UNITY_VERSION = "2018.4.12f1"
GAME_VERSION_CODE = "2019121229"

URL_GUEST_REGISTER = "https://100067.connect.garena.com/api/v2/oauth/guest:register"
URL_TOKEN_GRANT = "https://100067.connect.garena.com/api/v2/oauth/guest/token:grant"
URL_TOKEN_GRANT_LEGACY = "https://100067.connect.garena.com/oauth/guest/token/grant"

REGION_LANG = {"BD": "bn", "IND": "hi", "BR": "pt", "US": "en", "NA": "en", "SAC": "es"}
REGION_FILE = {"BD": "account_bd.txt", "IND": "account_ind.txt", "BR": "account_br.txt",
               "US": "account_br.txt", "NA": "account_br.txt", "SAC": "account_br.txt"}

REGIONAL_IPS = {
    "BD": ["103.145.210.140", "103.191.178.178", "103.205.180.12", "103.108.144.50"],
    "IND": ["103.212.144.10", "49.36.128.45", "106.51.72.18"],
    "BR": ["177.71.128.15", "187.45.192.20", "200.160.2.10"],
    "US": ["104.244.42.10", "172.56.21.14"],
}
REGIONAL_AREAS = {
    "BD": [("Dhaka", "A"), ("Chittagong", "B"), ("Rajshahi", "C"), ("Sylhet", "E"), ("Khulna", "D")],
    "IND": [("Mumbai", "A"), ("Delhi", "B"), ("Bangalore", "C"), ("Kolkata", "D")],
    "BR": [("Sao Paulo", "A"), ("Rio de Janeiro", "B")],
    "US": [("New York", "A"), ("Los Angeles", "B")],
}
DEVICE_MODELS = [
    ("Redmi Note 12 Pro", "13"), ("Samsung SM-M135F", "13"), ("Realme RMX3630", "12"),
    ("Vivo V2149", "13"), ("OnePlus CPH2411", "13"), ("Poco M4 Pro 5G", "12"),
]
DEVICES = [
    ("Redmi Note 12 Pro", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 618", "OpenGL ES 3.2"),
    ("Samsung SM-M135F", "Android OS 13 / API-33 (TP1A.220624.014)", "Mali-G68", "OpenGL ES 3.2"),
    ("Realme RMX3630", "Android OS 12 / API-31 (SP1A.210812.016)", "Adreno (TM) 610", "OpenGL ES 3.2"),
    ("OnePlus CPH2411", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 730", "OpenGL ES 3.2"),
]

FIELD_22 = bytes.fromhex(
    "47475245010101006d020000b260ee08e1f86b4c57f9c70f86bba26ed5d1436bcf52e142db3249d905eded757764991ca31a8373cdd26eab"
    "91b80f3f1f6f262f4f10b895d7b6937ddba30a27197453890e9da49373f736c679b8254e2f8e1623e91084a5fdd5374fe478ff99e010834553fddeb"
    "0bec4018d142e49df9bb236675b67e852f92a43586f7a7d4d0d7a197a1d4da32714dab4d069ad53214e2c33b3877420a12459738c4c619cbd815fa8"
    "78bbd104776bb3e1ac7818d5397b04a666ac57f682763ff2df31bc2f846ddc7904f3dce1bda0c4b01f9698e9166f98c84f92640abe3f6317834a42e"
    "5c12573b46842c1a6ea8fe6ca9c006dca48a2087e1f983dfb5692771e4a0b15b337ad669b1d08b40862b176bace5331b49a767375b1a8469012aa70"
    "a67b55fe71b72478201d0b3ac7269c064c960361e92ee7ba8a42cc6b582bf9b965fb388fa9172ad44c4b073ac23c02080a6bcd106b691ffdf4c7cf7"
    "1e42f2063fcf196e9bddc5e85be1fe5048eb1b31b460efbb46d76195eef9904c4cba326f2e17ff51fec17dd965aa06dadd4ab07d6966e4a7c38e8af"
    "d66dfde56c872bb87516a8f7313c797e4d80e5ad4a5f7afad95c1e0449254adae052e71a3fb98399f93ab30848e0d23252dd45e6fd41bc5fa7303df"
    "b846a8fd713a0032a0b0ae96dfba1bbe41d20abd8099e2cb7fccc329d25bd153029139ef05d090a5093ea557693c0a8d491395b8a23ca844b3887dd"
    "5dfc29ac06f4b9be87883a793211b973465e2644c4f5de02b8ab01571401203fc2740423826858cc6da0194c195d27aac4ec4b9d23d506c1501d064"
    "40aca3fc180926d75d4a004d3dff21eb4ea1e8c86e6c9627248eff953e1d192d5c8efc006a7e512388ef2ebdb72ee3ad42d719f28e8f994e12ebf4c"
    "79f2ffe3abd7408ccd2236a7b89b2606247a732c10c4"
)
KEYSTREAM = bytes([
    0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30,
    0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
    0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31,
    0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30
])
DEFAULT_VERCFG_SIGN = "1.ca0297f5195a4bdf"
_VERCFG_SIGN = {}

_REAL_CLIENT_PROFILE = {
    8:  "Android OS 10 / API-29 (QQ3A.200805.001/135998ea76)",
    9:  "Handheld",
    12: 1666, 13: 750, 14: "400",
    15: "ARM64 FP ASIMD AES | 2304 | 8",
    16: 5602, 17: "Adreno (TM) 618",
    18: "OpenGL ES 3.2 V@415.0 (GIT@29668c6, I386ada412e, 1599643163) (Date:09/09/20)",
    24: "Handheld", 25: "Xiaomi POCO X3",
    57: "7428b253defc164018c604a1ebbfebdf",
    60: 107339, 61: 98183, 62: 2477, 63: 673, 64: 98311, 65: 107339, 66: 98311, 67: 107339,
    74: "/data/app/com.dts.freefireth-cXks8_q21Wm61sLpm1Mwkw==/lib/arm64",
    77: "b8e0cd5e295eee42f5860d3c86e483dd|/data/app/com.dts.freefireth-cXks8_q21Wm61sLpm1Mwkw==/base.apk",
    90: "Mymensingh", 91: "H",
    94: "KqsHTwUcsotzm7T5wpHoa7zprR/0nb96MPMDflVhet3xaqMVtM9nR8cyff0bn0DL/AqN+M57YFwW+60+kUocBgoAwICMqslgRX9NHghmHqoVcF9O",
    96: '{"cur_rate":[50,30,60,90,120],"support_etc2":false}',
    104: 25589, 105: 1,
    106: "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|a4332cb1c1a84e51dd77441e4856ed5a",
    107: DEFAULT_VERCFG_SIGN,
}


def encode_varint(n):
    res = bytearray()
    while True:
        towrite = n & 0x7F
        n >>= 7
        if n:
            res.append(towrite | 0x80)
        else:
            res.append(towrite)
            break
    return bytes(res)


def decode_varint(data, offset):
    result, shift = 0, 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, offset
        shift += 7
        if shift > 64:
            return None, offset
    return None, offset


def decode_protobuf_dict(data):
    result, offset = {}, 0
    while offset < len(data):
        tag, offset = decode_varint(data, offset)
        if tag is None:
            break
        wire_type, field_num = tag & 0x07, str(tag >> 3)
        if wire_type == 0:
            val, offset = decode_varint(data, offset)
            result[field_num] = {"type": "int", "data": val}
        elif wire_type == 2:
            length, offset = decode_varint(data, offset)
            if length is None or offset + length > len(data):
                break
            val_bytes = data[offset:offset + length]
            offset += length
            try:
                result[field_num] = {"type": "str", "data": val_bytes.decode("utf-8")}
            except Exception:
                result[field_num] = {"type": "bytes", "data": val_bytes}
        elif wire_type == 1:
            offset += 8
        elif wire_type == 5:
            offset += 4
        else:
            break
    return result


def create_proto(fields):
    buf = bytearray()
    for fn in sorted(int(k) for k in fields.keys()):
        value = fields[fn] if fn in fields else fields.get(str(fn))
        if value is None:
            continue
        if isinstance(value, bool):
            buf.extend(encode_varint((fn << 3) | 0)); buf.extend(encode_varint(int(value)))
        elif isinstance(value, int):
            buf.extend(encode_varint((fn << 3) | 0)); buf.extend(encode_varint(value))
        elif isinstance(value, str):
            enc = value.encode("utf-8")
            buf.extend(encode_varint((fn << 3) | 2)); buf.extend(encode_varint(len(enc))); buf.extend(enc)
        elif isinstance(value, (bytes, bytearray)):
            buf.extend(encode_varint((fn << 3) | 2)); buf.extend(encode_varint(len(value))); buf.extend(value)
        elif isinstance(value, dict):
            sub = create_proto(value)
            buf.extend(encode_varint((fn << 3) | 2)); buf.extend(encode_varint(len(sub))); buf.extend(sub)
    return bytes(buf)


_FIELD_102 = create_proto({8: 3602980918476556118})


def _msdk_ua(lang, region, game_version):
    model, android_ver = random.choice(DEVICE_MODELS)
    return f"GarenaMSDK/4.0.44({model};Android {android_ver};{lang};{region.upper()};app {game_version} {GAME_VERSION_CODE};)"


def generate_password():
    chars = string.digits + string.ascii_uppercase
    return "NBRYX_" + "".join(secrets.choice(chars) for _ in range(10))


SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_SMALLCAPS = {"ᴀ": "A", "ʙ": "B", "ᴄ": "C", "ᴅ": "D", "ᴇ": "E", "ꜰ": "F", "ɢ": "G", "ʜ": "H",
              "ɪ": "I", "ᴊ": "J", "ᴋ": "K", "ʟ": "L", "ᴍ": "M", "ɴ": "N", "ᴏ": "O", "ᴘ": "P",
              "ʀ": "R", "ꜱ": "S", "ᴛ": "T", "ᴜ": "U", "ᴠ": "V", "ᴡ": "W", "ʏ": "Y", "ᴢ": "Z"}


BOT_NAME_PREFIX = os.environ.get("BOT_NAME_PREFIX", "ᴏᴘᴜʀʙᴏ")


def generate_name(prefix=None):
    return (prefix or BOT_NAME_PREFIX) + "".join(random.choices(SUPERSCRIPT_DIGITS, k=5))


def ascii_name(prefix=None):
    prefix = prefix or BOT_NAME_PREFIX
    p = "".join(_SMALLCAPS.get(c, c) for c in unicodedata.normalize("NFKD", prefix)
                if _SMALLCAPS.get(c, c).isascii() and _SMALLCAPS.get(c, c).isalnum()).upper() or "OPURBO"
    return generate_name(p)


def fetch_version_config(region, session):
    """Returns (release_ver, game_version, login_url, gop_url, app_version)."""
    reg = region.upper()
    app_version = "1.134.1"
    try:
        ps = session.get("https://play.google.com/store/apps/details?id=com.dts.freefireth&hl=en&gl=US",
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=(2.0, 2.5), verify=False)
        if ps.status_code == 200:
            matches = re.findall(r'\[\[\["(\d+\.\d+\.\d+)"\]\]', ps.text)
            if matches:
                best = max(matches, key=lambda v: tuple(int(x) for x in v.split(".")))
                if tuple(int(x) for x in best.split(".")) >= (1, 134, 1):
                    app_version = best
    except Exception:
        pass
    lang = REGION_LANG.get(reg, "en")
    url = (f"https://version.ggwhitehawk.com/live/ver.php?version={app_version}"
           f"&lang={lang}&device=android&channel=android&appstore=googleplay"
           f"&region={reg}&whitelist_version=1.3.0&whitelist_sp_version=1.0.0")
    res = ("OB56", "1.132.21", "https://loginbp.ppmainecoonghj.com/", "https://100067.connect.garena.com", app_version)
    for _ in range(2):
        try:
            r = session.get(url, timeout=(3.5, 5.0), verify=False)
            if r.status_code == 200:
                j = r.json()
                server_url = j.get("server_url") or "https://loginbp.ppmainecoonghj.com/"
                if not str(server_url).startswith(("http://", "https://")):
                    server_url = "https://" + str(server_url)
                gops = [u.strip() for u in str(j.get("gop_url", "")).split(";") if u.strip()]
                gop_1 = gops[0] if gops else "https://100067.connect.garena.com"
                if not str(gop_1).startswith(("http://", "https://")):
                    gop_1 = "https://" + str(gop_1)
                if j.get("vercfg_sign"):
                    _VERCFG_SIGN[reg] = str(j["vercfg_sign"])
                res = (str(j.get("latest_release_version") or "OB56"),
                       str(j.get("remote_version") or "1.132.21"),
                       str(server_url), str(gop_1), app_version)
                break
        except Exception:
            time.sleep(0.25)
    return res


def build_login_payload(access_token, open_id, platform, game_version, lang, region, client_ip, device_id, dev_prof):
    plat_str = str(platform)
    plat_int = int(platform) if str(platform).isdigit() else 4
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    reg = region.upper()
    major = dict(_REAL_CLIENT_PROFILE)
    area_city, area_state = random.choice(REGIONAL_AREAS.get(reg, REGIONAL_AREAS["BD"]))
    major[90], major[91] = area_city, area_state
    major[107] = _VERCFG_SIGN.get(reg, DEFAULT_VERCFG_SIGN)
    if dev_prof:
        major[8] = dev_prof["system_software"]; major[17] = dev_prof["gpu_renderer"]
        major[18] = dev_prof["gpu_version"]; major[25] = dev_prof["model"]
    major.update({
        3: now_str, 4: "free fire", 5: 1 if plat_str in ("1", "4") else plat_int,
        7: str(game_version), 11: "WIFI", 19: device_id, 20: client_ip, 21: lang,
        22: str(open_id), 23: plat_str, 26: reg, 29: str(access_token), 30: 1,
        42: "WIFI", 73: 2, 76: 1, 78: 3, 79: 2, 81: "64", 83: GAME_VERSION_CODE,
        85: 3, 86: "OpenGLES2", 87: 4095, 88: plat_int, 92: random.randint(5000, 9000),
        93: "android", 95: 111207, 97: 1, 98: 1, 99: plat_str, 100: plat_str, 102: _FIELD_102,
    })
    cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
    return cipher.encrypt(pad(create_proto(major), AES.block_size))


class GuestCreator:
    def __init__(self):
        self.session = requests.Session()
        self.last_error = ""
        self.rate_limited = False

    def register(self, password, lang, region, game_version, app_version, release_version):
        body = {"password": password, "app_id": APP_ID, "client_type": 2, "source": 2}
        data_str = json.dumps(body, separators=(",", ":"))
        sig = hmac.new(API_SECRET.encode(), data_str.encode(), hashlib.sha256).hexdigest()
        headers = {
            "Accept": "application/json", "Content-Type": "application/json",
            "User-Agent": _msdk_ua(lang, region, game_version or app_version),
            "X-GA-SV": str(int(time.time())), "ReleaseVersion": str(release_version),
            "Authorization": f"Signature {sig}",
        }
        try:
            resp = self.session.post(URL_GUEST_REGISTER, headers=headers, data=data_str, verify=False, timeout=(6, 9))
            if resp.status_code == 200:
                rj = resp.json()
                uid = (rj.get("data") or {}).get("uid") or rj.get("uid")
                if uid:
                    return int(uid)
                self.last_error = f"register missing uid: {str(rj)[:120]}"
                return None
            self.last_error = f"register HTTP {resp.status_code}: {resp.text[:120]}"
            if resp.status_code == 429 or "1006" in resp.text:
                self.rate_limited = True
            return None
        except Exception as e:
            self.last_error = f"register exc: {str(e)[:120]}"
            return None

    def grant(self, uid, password, lang, region, game_version, app_version, release_version):
        body = {"uid": uid, "password": password, "client_id": APP_ID,
                "client_secret": API_SECRET, "client_type": 2, "response_type": "token"}
        headers = {
            "Accept": "application/json", "Content-Type": "application/json",
            "User-Agent": _msdk_ua(lang, region, game_version or app_version),
            "X-GA-SV": str(int(time.time())), "ReleaseVersion": str(release_version),
        }
        for attempt in range(3):
            try:
                resp = self.session.post(URL_TOKEN_GRANT, headers=headers, json=body, verify=False, timeout=(6, 9))
                if resp.status_code == 200:
                    data = resp.json().get("data", {})
                    if data.get("open_id") and data.get("access_token"):
                        return data
                    self.last_error = f"grant missing fields: {str(resp.json())[:120]}"
                else:
                    self.last_error = f"grant HTTP {resp.status_code}: {resp.text[:120]}"
                    if resp.status_code == 429:
                        self.rate_limited = True
                        return None
            except Exception as e:
                self.last_error = f"grant exc: {str(e)[:120]}"
            # legacy fallback
            try:
                leg = self.session.post(URL_TOKEN_GRANT_LEGACY, data={
                    "uid": str(uid), "password": password, "response_type": "token",
                    "client_type": "2", "client_secret": API_SECRET, "client_id": str(APP_ID)},
                    headers={"User-Agent": "Dalvik/2.1.0 (Linux; U; Android 12; SM-G998B Build/SP1A.210812.016)",
                             "Content-Type": "application/x-www-form-urlencoded"},
                    verify=False, timeout=(6, 9))
                if leg.status_code == 200:
                    lj = leg.json()
                    if lj.get("open_id") and lj.get("access_token"):
                        return lj
            except Exception:
                pass
            time.sleep(0.5 * (attempt + 1))
        return None

    def major_register(self, release_v, access_token, open_id, name, game_version, login_url, lang):
        url = f"{login_url.rstrip('/')}/MajorRegister"
        field14 = bytes(ord(c) ^ KEYSTREAM[i % 32] for i, c in enumerate(open_id))
        fields = {1: name, 2: access_token, 3: open_id, 5: 102000007, 6: 4, 7: 1, 13: 1,
                  14: field14, 15: lang, 16: 2, 20: game_version, 21: 1, 22: FIELD_22}
        cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
        payload = cipher.encrypt(pad(create_proto(fields), AES.block_size))
        hdrs = {
            "Accept": "*/*", "Accept-Encoding": "deflate, gzip", "Authorization": "Bearer ",
            "Content-Type": "application/x-www-form-urlencoded", "ReleaseVersion": str(release_v),
            "User-Agent": f"UnityPlayer/{UNITY_VERSION} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "X-GA": "v1 1", "X-GA-SV": str(int(time.time())), "X-Unity-Version": UNITY_VERSION,
        }
        for attempt in range(3):
            try:
                resp = self.session.post(url, headers=hdrs, data=payload, verify=False, timeout=(6, 9))
                if resp.status_code == 200:
                    return True
                self.last_error = f"MajorRegister HTTP {resp.status_code}"
            except Exception as e:
                self.last_error = f"MajorRegister exc: {str(e)[:100]}"
            time.sleep(0.3 * (attempt + 1))
        return False

    def major_login(self, payload, login_url, release_version):
        url = f"{login_url.rstrip('/')}/MajorLogin"
        host = login_url.replace("https://", "").replace("http://", "").split("/")[0]
        hdrs = {
            "Host": host, "Accept": "*/*", "Accept-Encoding": "deflate, gzip",
            "Authorization": "Bearer ", "Content-Type": "application/x-www-form-urlencoded",
            "ReleaseVersion": str(release_version),
            "User-Agent": f"UnityPlayer/{UNITY_VERSION} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "X-GA": "v1 1", "X-GA-SV": str(int(time.time())), "X-Unity-Version": UNITY_VERSION,
        }
        for attempt in range(3):
            try:
                resp = self.session.post(url, headers=hdrs, data=payload, verify=False, timeout=(6, 9))
                if resp.status_code != 200 or len(resp.content) < 40:
                    self.last_error = f"MajorLogin HTTP {resp.status_code} len={len(resp.content)}"
                    time.sleep(0.3 * (attempt + 1))
                    continue
                if b"Protection Bypass" in resp.content or b"account banned" in resp.content.lower():
                    self.last_error = "MajorLogin blocked/banned response"
                    return None
                best, best_score = None, -1
                for offset in [0, 64, 48, 32, 80, 16, 128, 8, 96, 60, 56, 40, 24, 20, 12, 4]:
                    if offset >= len(resp.content):
                        continue
                    cand = decode_protobuf_dict(resp.content[offset:])
                    if not cand:
                        continue
                    keys = set(cand.keys())
                    score = len(cand) + (100 if "8" in keys else 0) + (50 if "10" in keys else 0)
                    if score > best_score:
                        best, best_score = cand, score
                    if "8" in keys and "10" in keys:
                        break
                if best and "8" in best:
                    return best
                self.last_error = "MajorLogin protobuf missing JWT"
            except Exception as e:
                self.last_error = f"MajorLogin exc: {str(e)[:100]}"
            time.sleep(0.3 * (attempt + 1))
        return None

    def choose_region(self, region, jwt_token, login_url, release_version):
        url = f"{login_url.rstrip('/')}/ChooseRegion"
        cipher = AES.new(AES_KEY, AES.MODE_CBC, AES_IV)
        payload = cipher.encrypt(pad(create_proto({1: region.upper()}), AES.block_size))
        hdrs = {
            "Accept-Encoding": "gzip", "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/x-www-form-urlencoded", "ReleaseVersion": str(release_version),
            "User-Agent": f"UnityPlayer/{UNITY_VERSION} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "X-GA": "v1 1", "X-GA-SV": str(int(time.time())), "X-Unity-Version": UNITY_VERSION,
        }
        for attempt in range(3):
            try:
                r = self.session.post(url, data=payload, headers=hdrs, verify=False, timeout=(5, 7))
                if r.status_code == 200:
                    return True
            except Exception:
                pass
            time.sleep(0.25 * (attempt + 1))
        return False


def _gd(rj, k):
    if not rj:
        return None
    v = rj.get(str(k))
    if isinstance(v, dict) and "data" in v:
        return v["data"]
    return v


def create_one(region="BD"):
    """Create one guest account. Returns dict(uid, password, name, region, account_id) or None."""
    reg = region.upper()
    api = GuestCreator()
    release_v, game_version, login_url, gop_url, app_version = fetch_version_config(reg, api.session)
    lang = REGION_LANG.get(reg, "en")

    for _attempt in range(2):
        password = generate_password()
        uid = api.register(password, lang, reg, game_version, app_version, release_v)
        if not uid:
            if api.rate_limited:
                create_one.rate_limited = True
                return None
            continue
        tok = api.grant(uid, password, lang, reg, game_version, app_version, release_v)
        if not tok:
            if api.rate_limited:
                create_one.rate_limited = True
                return None
            continue
        open_id, access_token = tok["open_id"], tok["access_token"]
        platform = tok.get("platform", 4)
        client_ip = random.choice(REGIONAL_IPS.get(reg, REGIONAL_IPS["BD"]))
        device_id = f"Google|{uuid.uuid4()}"
        dev = random.choice(DEVICES)
        dev_prof = {"model": dev[0], "system_software": dev[1], "gpu_renderer": dev[2], "gpu_version": dev[3]}

        nick, mreg_ok = None, False
        for nick_try in range(4):
            nick = generate_name() if nick_try < 2 else ascii_name()
            if api.major_register(release_v, access_token, open_id, nick, game_version, login_url, lang):
                mreg_ok = True
                break
            time.sleep(0.25)
        if not mreg_ok:
            continue

        res_json = None
        for _ in range(3):
            mp = build_login_payload(access_token, open_id, platform, game_version, lang, reg, client_ip, device_id, dev_prof)
            res_json = api.major_login(mp, login_url, release_v)
            if res_json and "8" in res_json:
                break
            time.sleep(0.25)
        if not res_json:
            continue
        jwt_token = _gd(res_json, 8)
        server_url = _gd(res_json, 10)
        account_id = _gd(res_json, 1)
        if not jwt_token:
            continue
        if not server_url:
            api.choose_region(reg, jwt_token, login_url, release_v)
            for _ in range(3):
                mp2 = build_login_payload(access_token, open_id, platform, game_version, lang, reg, client_ip, device_id, dev_prof)
                res2 = api.major_login(mp2, login_url, release_v)
                if res2 and "10" in res2:
                    res_json = res2
                    break
                time.sleep(0.25)
            jwt_token = _gd(res_json, 8) or jwt_token
            server_url = _gd(res_json, 10)
            account_id = _gd(res_json, 1) or account_id
        if not server_url:
            continue
        return {"uid": str(uid), "password": password, "name": nick, "region": reg,
                "account_id": str(account_id or ""), "server_url": str(server_url),
                "release_version": release_v}
    create_one.last_error = api.last_error
    return None


create_one.rate_limited = False
create_one.last_error = ""


def account_file(region):
    return os.path.join(DATA_DIR, REGION_FILE.get(region.upper(), "account_bd.txt"))


def load_existing_uids(region):
    path = account_file(region)
    uids = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if ":" in line:
                    uids.add(line.split(":", 1)[0].strip())
    return uids


def generate_accounts(region, count, gap=2.6, log=print):
    """Generate up to `count` accounts for region. Stops early on 429.
    Returns (created_list, stopped_reason)."""
    reg = region.upper()
    existing = load_existing_uids(reg)
    created = []
    path = account_file(reg)
    for i in range(count):
        if i > 0:
            time.sleep(gap + random.uniform(0.2, 0.7))
        acc = create_one(reg)
        if acc is None:
            if create_one.rate_limited:
                log(f"[!] Garena 429 rate-limit — stopping at {len(created)}/{count}. Try again later.")
                return created, "rate_limited"
            log(f"[-] create failed ({i+1}/{count}): {create_one.last_error}")
            continue
        if acc["uid"] in existing:
            continue
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{acc['uid']}:{acc['password']}\n")
        existing.add(acc["uid"])
        created.append(acc)
        log(f"[+] {len(created)}/{count} {reg} uid={acc['uid']} name={acc['name']} account_id={acc['account_id']}")
    return created, "done"


if __name__ == "__main__":
    import sys
    region = sys.argv[1] if len(sys.argv) > 1 else "BD"
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    created, reason = generate_accounts(region, count)
    print(f"Done: {len(created)} created for {region} ({reason}) -> {account_file(region)}")
