from __future__ import annotations

import datetime
from pathlib import Path
from PIL import Image, ImageDraw
from services import i18n


# ── Saf Python ISO 18004 QR Kod Üretici (Sürüm 3-L, 29x29, 53 bayta kadar) ────
def _gf_mul(a: int, b: int) -> int:
    res = 0
    while b:
        if b & 1:
            res ^= a
        a <<= 1
        if a & 0x100:
            a ^= 0x11D
        b >>= 1
    return res


def _rs_generator(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        root = 1
        for _ in range(i):
            root = _gf_mul(root, 2)
        nxt = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, root)
        poly = nxt
    return poly


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    rem = data + [0] * ec_len
    for i in range(len(data)):
        coef = rem[i]
        if coef != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], coef)
    return rem[len(data):]


def make_qr_matrix(payload: str) -> list[list[bool]]:
    """Version 3-L (29x29) gerçek taranabilir ISO 18004 QR matrisi üretir."""
    raw = payload.encode("utf-8")[:53]
    bits: list[int] = []

    def add_bits(val: int, count: int):
        for shift in range(count - 1, -1, -1):
            bits.append((val >> shift) & 1)

    add_bits(0b0100, 4)          # Byte mode
    add_bits(len(raw), 8)        # Character count
    for b in raw:
        add_bits(b, 8)
    data_cap_bits = 55 * 8       # Version 3-L: 55 data codewords, 15 EC codewords
    add_bits(0, min(4, data_cap_bits - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)
    codewords = []
    for i in range(0, len(bits), 8):
        byte = 0
        for b in bits[i:i + 8]:
            byte = (byte << 1) | b
        codewords.append(byte)
    pad_bytes = [0xEC, 0x11]
    idx = 0
    while len(codewords) < 55:
        codewords.append(pad_bytes[idx % 2])
        idx += 1

    ec = _rs_remainder(codewords, 15)
    stream = codewords + ec

    size = 29
    mat: list[list[int | None]] = [[None] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: int, lock: bool = True):
        if 0 <= r < size and 0 <= c < size:
            mat[r][c] = val
            if lock:
                reserved[r][c] = True

    def place_finder(r0: int, c0: int):
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < size and 0 <= cc < size:
                    if 0 <= r <= 6 and 0 <= c <= 6:
                        dark = (
                            r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4)
                        )
                        set_mod(rr, cc, 1 if dark else 0)
                    else:
                        set_mod(rr, cc, 0)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Alignment pattern at (22, 22) for Version 3
    for r in range(-2, 3):
        for c in range(-2, 3):
            dark = max(abs(r), abs(c)) in (0, 2)
            set_mod(22 + r, 22 + c, 1 if dark else 0)

    # Timing patterns
    for i in range(8, size - 8):
        val = 1 if i % 2 == 0 else 0
        set_mod(6, i, val)
        set_mod(i, 6, val)

    # Dark module
    set_mod(size - 8, 8, 1)

    # Reserve format info cells
    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True

    # Place data bits (zigzag) with mask 0: (r + c) % 2 == 0
    bit_stream = []
    for cw in stream:
        for s in range(7, -1, -1):
            bit_stream.append((cw >> s) & 1)

    bi = 0
    col = size - 1
    up = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if up else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    bit = bit_stream[bi] if bi < len(bit_stream) else 0
                    bi += 1
                    if (r + c) % 2 == 0:
                        bit ^= 1
                    mat[r][c] = bit
        col -= 2
        up = not up

    # Format info for EC level L (01) + mask 0 (000) -> 0b111011111000100
    fmt = 0b111011111000100
    fmt_bits = [(fmt >> i) & 1 for i in range(14, -1, -1)]
    coords1 = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
               (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    coords2 = [(size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8), (size - 5, 8),
               (size - 6, 8), (size - 7, 8), (8, size - 8), (8, size - 7), (8, size - 6),
               (8, size - 5), (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1)]
    for i, b in enumerate(fmt_bits):
        r1, c1 = coords1[i]
        r2, c2 = coords2[i]
        mat[r1][c1] = b
        mat[r2][c2] = b

    return [[bool(cell) for cell in row] for row in mat]


def make_qr_image(payload: str, box_size: int = 7, border: int = 3) -> Image.Image:
    mat = make_qr_matrix(payload)
    n = len(mat)
    img_size = (n + 2 * border) * box_size
    img = Image.new("RGB", (img_size, img_size), "#FFFFFF")
    draw = ImageDraw.Draw(img)
    for r, row in enumerate(mat):
        for c, dark in enumerate(row):
            if dark:
                x0 = (c + border) * box_size
                y0 = (r + border) * box_size
                draw.rectangle((x0, y0, x0 + box_size - 1, y0 + box_size - 1), fill="#1A1F26")
    return img


def qr_payload_for_reservation(res, branch=None) -> str:
    city = branch.city if branch else res.branch_id
    return f"LOFTHOUSE|{res.reservation_id}|R{res.room_id}|{city}|{res.check_in}>{res.check_out}"


# ── Saf Python PDF Rezervasyon Fişi Üretici (Harici paket gerekmez) ───────────
def _ascii_safe(text: str) -> str:
    tr_map = str.maketrans("çÇğĞıİöÖşŞüÜ—–•·→★", "cCgGiIoOsSuU--.*>*")
    s = str(text).translate(tr_map)
    s = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in s)
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def generate_receipt_pdf(res, output_path: Path, branch=None) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = qr_payload_for_reservation(res, branch)
    qr = make_qr_matrix(payload)

    city_txt = f"{branch.city}, {branch.country}" if branch else res.branch_id
    addr_txt = branch.address if branch else "10-15 Fontanka Embankment"
    phone_txt = branch.phone if branch else "+7 (812) 123-45-67"
    nightly_str = i18n.format_price(res.price_per_night, branch)
    total_str = i18n.format_price(res.total_price, branch)

    cmds: list[str] = []
    # Dark header banner
    cmds.append("0.145 0.169 0.200 rg 0 710 595 132 re f")
    cmds.append("0.831 0.753 0.498 rg 0 706 595 4 re f")

    def draw_text(x: float, y: float, size: int, txt: str, bold: bool = False, rgb=(0.12, 0.14, 0.18)):
        font = "/F2" if bold else "/F1"
        r, g, b = rgb
        cmds.append(f"BT {font} {size} Tf {r:.3f} {g:.3f} {b:.3f} rg {x:.1f} {y:.1f} Td ({_ascii_safe(txt)}) Tj ET")

    draw_text(44, 790, 26, "LOFTHOUSE BOUTIQUE HOTEL", bold=True, rgb=(0.831, 0.753, 0.498))
    draw_text(44, 764, 12, f"RESERVATION RECEIPT & RECEPTION QR PASS  |  {city_txt}", rgb=(0.92, 0.94, 0.96))
    draw_text(44, 742, 10, f"{addr_txt}  |  {phone_txt}", rgb=(0.72, 0.75, 0.80))
    draw_text(44, 722, 10, f"Issued: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}", rgb=(0.72, 0.75, 0.80))

    # Reservation code highlight box
    cmds.append("0.96 0.95 0.91 rg 44 635 330 52 re f")
    cmds.append("0.831 0.753 0.498 RG 1.2 w 44 635 330 52 re S")
    draw_text(58, 668, 9, "RESERVATION CODE", bold=True, rgb=(0.45, 0.39, 0.22))
    draw_text(58, 646, 18, res.reservation_id, bold=True, rgb=(0.14, 0.17, 0.20))
    draw_text(240, 650, 11, f"STATUS: {res.status.upper()}", bold=True, rgb=(0.14, 0.45, 0.25))

    # Details table
    rows = [
        ("Hotel Branch", city_txt),
        ("Guest Name", res.guest.full_name),
        ("Email", res.guest.email or "-"),
        ("Phone", res.guest.phone or "-"),
        ("Room", f"Room #{res.room_id} ({res.room_name})"),
        ("Check-in", f"{res.check_in} (from 14:00)"),
        ("Check-out", f"{res.check_out} (until 12:00)"),
        ("Guests / Nights", f"{res.guests_count} guest(s)  /  {res.nights} night(s)"),
        ("Average Nightly Rate", nightly_str),
        ("TOTAL PAID / DUE", total_str),
    ]
    y = 595
    for idx, (k, v) in enumerate(rows):
        if idx % 2 == 0:
            cmds.append(f"0.96 0.965 0.975 rg 44 {y - 8} 330 24 re f")
        is_total = idx == len(rows) - 1
        draw_text(54, y, 10 if not is_total else 11, k, bold=True, rgb=(0.25, 0.28, 0.34))
        draw_text(195, y, 10 if not is_total else 12, v, bold=is_total, rgb=(0.10, 0.12, 0.16))
        y -= 28

    # Vector QR code on the right
    qr_x0, qr_y0 = 404.0, 518.0
    mod = 4.6
    qr_size = len(qr) * mod
    cmds.append(f"1 1 1 rg {qr_x0 - 10:.1f} {qr_y0 - 10:.1f} {qr_size + 20:.1f} {qr_size + 20:.1f} re f")
    cmds.append(f"0.831 0.753 0.498 RG 1.2 w {qr_x0 - 10:.1f} {qr_y0 - 10:.1f} {qr_size + 20:.1f} {qr_size + 20:.1f} re S")
    cmds.append("0.10 0.12 0.15 rg")
    n = len(qr)
    for r, row in enumerate(qr):
        for c, dark in enumerate(row):
            if dark:
                x = qr_x0 + c * mod
                y_box = qr_y0 + (n - 1 - r) * mod
                cmds.append(f"{x:.2f} {y_box:.2f} {mod:.2f} {mod:.2f} re f")

    draw_text(404, 492, 9, "SCAN AT RECEPTION DESK", bold=True, rgb=(0.25, 0.28, 0.34))
    draw_text(404, 478, 8, res.reservation_id, rgb=(0.45, 0.48, 0.52))

    # Footer note
    cmds.append("0.85 0.87 0.90 RG 0.8 w 44 120 m 551 120 l S")
    draw_text(44, 100, 9, "Thank you for choosing LoftHouse Boutique Hotel. Please present this QR code at check-in.", rgb=(0.35, 0.38, 0.44))
    draw_text(44, 84, 9, "24/7 Reception & Support: support@lofthouse.hotel", rgb=(0.35, 0.38, 0.44))

    stream_bytes = "\n".join(cmds).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >> endobj\n"
        ),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n",
        (
            f"6 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream endobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )

    output_path.write_bytes(bytes(pdf))
    return output_path
