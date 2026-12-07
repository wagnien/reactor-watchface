"""Package Reactor into a signed, resource-only Wear OS APK (Watch Face Format).

Writes Android binary XML (AXML), the resource table (resources.arsc), a 4-byte aligned
zip, and an APK Signature Scheme v2 signature, all without the Android SDK.
"""
import hashlib, os, struct, sys, zlib, datetime
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding

RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "src", "main", "res")
PACKAGE = "com.reactor.watchface"
VERSION_CODE, VERSION_NAME = int(os.environ.get("VC", "1")), os.environ.get("VN", "1.0")
APP_NAME = "Reactor"
PKG_ID = 0x7F

ANDROID_NS = "http://schemas.android.com/apk/res/android"
ATTR_IDS = {"label": 0x01010001, "name": 0x01010003, "hasCode": 0x0101000C, "value": 0x01010024,
            "minSdkVersion": 0x0101020C, "versionCode": 0x0101021B, "versionName": 0x0101021C,
            "targetSdkVersion": 0x01010270, "required": 0x0101028E}

# Res_value data types
T_REF, T_STRING, T_INT_DEC, T_BOOL = 0x01, 0x03, 0x10, 0x12

# ---------------------------------------------------------------- resources
DRAWABLES = sorted(f[:-4] for f in os.listdir(f"{RES}/drawable-nodpi") if f.endswith(".png"))
TYPES = [  # (type name, [(entry name, file path in apk or None for string value)])
    ("drawable", [(n, f"res/drawable-nodpi-v4/{n}.png") for n in DRAWABLES]),
    ("font", [(f[:-4], f"res/font/{f}") for f in sorted(os.listdir(f"{RES}/font")) if f.endswith(".ttf")]),
    ("raw", [("watchface", "res/raw/watchface.xml")]),
    ("string", [("app_name", None)]),
    ("xml", [("watch_face_info", "res/xml/watch_face_info.xml")]),
]
RES_ID = {}
for t_i, (tname, entries) in enumerate(TYPES):
    for e_i, (ename, _) in enumerate(entries):
        RES_ID[f"@{tname}/{ename}"] = (PKG_ID << 24) | ((t_i + 1) << 16) | e_i

def align4(b):
    return b + b"\0" * (-len(b) % 4)

def string_pool(strings, utf8):
    offsets, data = [], b""
    for s in strings:
        offsets.append(len(data))
        if utf8:
            enc = s.encode("utf-8")
            def ln(n): return bytes([n]) if n < 0x80 else bytes([0x80 | (n >> 8), n & 0xFF])
            data += ln(len(s)) + ln(len(enc)) + enc + b"\0"
        else:
            enc = s.encode("utf-16-le")
            data += struct.pack("<H", len(enc) // 2) + enc + b"\0\0"
    data = align4(data)
    header_size = 28
    strings_start = header_size + 4 * len(strings)
    size = strings_start + len(data)
    hdr = struct.pack("<HHIIIIII", 0x0001, header_size, size, len(strings), 0, 0x100 if utf8 else 0, strings_start, 0)
    return hdr + b"".join(struct.pack("<I", o) for o in offsets) + data

def table_config(density=0):
    cfg = bytearray(64)
    struct.pack_into("<I", cfg, 0, 64)
    struct.pack_into("<H", cfg, 14, density)
    if density:
        struct.pack_into("<H", cfg, 24, 4)  # sdkVersion v4, as aapt2 adds for density qualifiers
    return bytes(cfg)

def build_arsc():
    values = []
    for _, entries in TYPES:
        for ename, path in entries:
            values.append(path if path else APP_NAME)
    gpool = string_pool(values, utf8=True)
    type_pool = string_pool([t for t, _ in TYPES], utf8=True)
    keys = [e for _, entries in TYPES for e, _ in entries]
    key_pool = string_pool(keys, utf8=True)

    body, vi, ki = b"", 0, 0
    for t_i, (tname, entries) in enumerate(TYPES):
        n = len(entries)
        spec = struct.pack("<HHIBBHI", 0x0202, 16, 16 + 4 * n, t_i + 1, 0, 0, n) + b"\0" * (4 * n)
        cfg = table_config(0xFFFF if tname == "drawable" else 0)
        hdr_size = 20 + len(cfg)
        entries_start = hdr_size + 4 * n
        offsets, edata = [], b""
        for _ in entries:
            offsets.append(len(edata))
            edata += struct.pack("<HHI", 8, 0, ki) + struct.pack("<HBBI", 8, 0, T_STRING, vi)
            vi += 1; ki += 1
        tchunk = (struct.pack("<HHIBBHII", 0x0201, hdr_size, entries_start + len(edata), t_i + 1, 0, 0, n, entries_start)
                  + cfg + b"".join(struct.pack("<I", o) for o in offsets) + edata)
        body += spec + tchunk

    pkg_header_size = 288
    name = PACKAGE.encode("utf-16-le").ljust(256, b"\0")
    type_off = pkg_header_size
    key_off = type_off + len(type_pool)
    pkg_size = pkg_header_size + len(type_pool) + len(key_pool) + len(body)
    pkg = (struct.pack("<HHII", 0x0200, pkg_header_size, pkg_size, PKG_ID) + name
           + struct.pack("<IIIII", type_off, len(TYPES), key_off, len(keys), 0) + type_pool + key_pool + body)
    return struct.pack("<HHII", 0x0002, 12, 12 + len(gpool) + len(pkg), 1) + gpool + pkg

# ---------------------------------------------------------------- binary XML
def build_axml(root):
    """root: (tag, [(ns|None, name, value)], [children]). Values: str, int, bool, or ('ref', '@type/name')."""
    attr_names, other = [], []
    def collect(node):
        tag, attrs, kids = node
        for ns, name, val in attrs:
            (attr_names if ns == ANDROID_NS else other).append(name)
            if isinstance(val, str): other.append(val)
            if isinstance(val, tuple): other.append(val[1])
        other.append(tag)
        for k in kids: collect(k)
    collect(root)
    android_attrs = sorted(set(attr_names), key=lambda a: ATTR_IDS[a])
    strings = android_attrs + ["android", ANDROID_NS]
    for s in other:
        if s not in strings: strings.append(s)
    idx = {s: i for i, s in enumerate(strings)}

    chunks = []
    resmap = b"".join(struct.pack("<I", ATTR_IDS[a]) for a in android_attrs)
    def node(t, ext):
        return struct.pack("<HHIII", t, 16, 16 + len(ext), 1, 0xFFFFFFFF) + ext
    chunks.append(node(0x0100, struct.pack("<II", idx["android"], idx[ANDROID_NS])))
    def emit(n):
        tag, attrs, kids = n
        def key(a): return ATTR_IDS.get(a[1], 0xFFFFFFFF) if a[0] == ANDROID_NS else 0xFFFFFFFF
        enc = b""
        for ns, name, val in sorted(attrs, key=key):
            nsi = idx[ns] if ns else 0xFFFFFFFF
            if isinstance(val, bool):
                raw, typ, data = idx[str(val).lower()] if str(val).lower() in idx else 0xFFFFFFFF, T_BOOL, 0xFFFFFFFF if val else 0
            elif isinstance(val, int):
                raw, typ, data = 0xFFFFFFFF, T_INT_DEC, val
            elif isinstance(val, tuple):
                raw, typ, data = idx[val[1]], T_REF, RES_ID[val[1]]
            else:
                raw, typ, data = idx[val], T_STRING, idx[val]
            enc += struct.pack("<IIIHBBI", nsi, idx[name], raw, 8, 0, typ, data)
        ext = struct.pack("<IIHHHHHH", 0xFFFFFFFF, idx[tag], 20, 20, len(attrs), 0, 0, 0) + enc
        chunks.append(node(0x0102, ext))
        for k in kids: emit(k)
        chunks.append(node(0x0103, struct.pack("<II", 0xFFFFFFFF, idx[tag])))
    emit(root)
    chunks.append(node(0x0101, struct.pack("<II", idx["android"], idx[ANDROID_NS])))
    pool = string_pool(strings, utf8=False)
    rm = struct.pack("<HHI", 0x0180, 8, 8 + len(resmap)) + resmap
    body = pool + rm + b"".join(chunks)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(body)) + body

A = ANDROID_NS
MANIFEST = ("manifest", [(A, "versionCode", VERSION_CODE), (A, "versionName", VERSION_NAME), (None, "package", PACKAGE)], [
    ("uses-sdk", [(A, "minSdkVersion", 34), (A, "targetSdkVersion", 34)], []),
    ("uses-feature", [(A, "name", "android.hardware.type.watch")], []),
    ("application", [(A, "label", ("ref", "@string/app_name")), (A, "hasCode", False)], [
        ("property", [(A, "name", "com.google.wear.watchface.format.version"), (A, "value", 2)], []),
        ("meta-data", [(A, "name", "com.google.android.wearable.standalone"), (A, "value", True)], []),
    ]),
])
WATCH_FACE_INFO = ("WatchFaceInfo", [], [
    ("Preview", [(None, "value", ("ref", "@drawable/preview"))], []),
    ("Editable", [(None, "value", "true")], []),
    ("MultipleInstancesAllowed", [(None, "value", "true")], []),
])

# ---------------------------------------------------------------- zip
def build_zip(files):
    """files: list of (name, bytes, compress). Returns zip bytes; stored data aligned to 4 bytes."""
    out, central = b"", b""
    dos_time, dos_date = 0, (1 << 5) | 1  # 1980-01-01, reproducible
    for name, data, compress in files:
        nb = name.encode()
        crc = zlib.crc32(data) & 0xFFFFFFFF
        if compress:
            co = zlib.compressobj(9, zlib.DEFLATED, -15); comp = co.compress(data) + co.flush(); method = 8
        else:
            comp, method = data, 0
        extra = b""
        if method == 0:
            pad = (-(len(out) + 30 + len(nb))) % 4
            extra = b"\0" * pad
        local = struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 0, method, dos_time, dos_date, crc, len(comp), len(data), len(nb), len(extra)) + nb + extra
        central += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, 0, method, dos_time, dos_date, crc, len(comp), len(data),
                               len(nb), 0, 0, 0, 0, 0, len(out)) + nb
        out += local + comp
    eocd = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(files), len(files), len(central), len(out), 0)
    return out + central + eocd

# ---------------------------------------------------------------- APK Signature Scheme v2
def lp(b): return struct.pack("<I", len(b)) + b

def chunk_digest(sections):
    digests = []
    for sec in sections:
        for i in range(0, len(sec), 1 << 20):
            c = sec[i:i + (1 << 20)]
            digests.append(hashlib.sha256(b"\xa5" + struct.pack("<I", len(c)) + c).digest())
    return hashlib.sha256(b"\x5a" + struct.pack("<I", len(digests)) + b"".join(digests)).digest()

def load_or_make_key(keydir):
    kp, cp = f"{keydir}/imperium_signing_key.pem", f"{keydir}/imperium_signing_cert.pem"
    if os.path.exists(kp):
        key = serialization.load_pem_private_key(open(kp, "rb").read(), None)
        cert = x509.load_pem_x509_certificate(open(cp, "rb").read())
        return key, cert
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Imperium Watch Face")])
    now = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now)
            .not_valid_after(now + datetime.timedelta(days=365 * 30)).sign(key, hashes.SHA256()))
    os.makedirs(keydir, exist_ok=True)
    open(kp, "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    open(cp, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    return key, cert

def sign_v2(zipdata, key, cert):
    eocd_off = zipdata.rfind(b"PK\x05\x06")
    cd_off = struct.unpack_from("<I", zipdata, eocd_off + 16)[0]
    entries, cd, eocd = zipdata[:cd_off], zipdata[cd_off:eocd_off], zipdata[eocd_off:]
    ALG = 0x0103  # RSASSA-PKCS1-v1_5 with SHA2-256
    digest = chunk_digest([entries, cd, eocd])
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    signed_data = lp(lp(struct.pack("<I", ALG) + lp(digest))) + lp(lp(cert_der)) + lp(b"")
    sig = key.sign(signed_data, padding.PKCS1v15(), hashes.SHA256())
    pub = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    signer = lp(signed_data) + lp(lp(struct.pack("<I", ALG) + lp(sig))) + lp(pub)
    v2_value = lp(lp(signer))
    pair = struct.pack("<QI", 4 + len(v2_value), 0x7109871A) + v2_value
    block_size = len(pair) + 8 + 16
    block = struct.pack("<Q", block_size) + pair + struct.pack("<Q", block_size) + b"APK Sig Block 42"
    new_eocd = bytearray(eocd)
    struct.pack_into("<I", new_eocd, 16, cd_off + len(block))
    return entries + block + cd + bytes(new_eocd)

# ---------------------------------------------------------------- main
def main(out_apk, keydir):
    files = [("AndroidManifest.xml", build_axml(MANIFEST), True), ("resources.arsc", build_arsc(), False)]
    for tname, entries in TYPES:
        for ename, path in entries:
            if not path: continue
            if tname == "drawable": data, comp = open(f"{RES}/drawable-nodpi/{ename}.png", "rb").read(), False
            elif tname == "font": data, comp = open(f"{RES}/font/{ename}.ttf", "rb").read(), True
            elif tname == "raw": data, comp = open(f"{RES}/raw/watchface.xml", "rb").read(), True
            else: data, comp = build_axml(WATCH_FACE_INFO), True
            files.append((path, data, comp))
    key, cert = load_or_make_key(keydir)
    apk = sign_v2(build_zip(files), key, cert)
    open(out_apk, "wb").write(apk)
    print(f"wrote {out_apk} ({len(apk)//1024} KB, {len(files)} files)")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
