import math, struct, zlib

def png_icon(size, filename):
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            nx = (x-size/2)/(size/2)
            ny = (y-size/2)/(size/2)
            d = math.sqrt(nx*nx + ny*ny)

            r, g, b = 5, 3, 20

            glow = max(0, 1-d) ** 3
            r += int(20*glow)
            g += int(15*glow)
            b += int(75*glow)

            orb = math.sqrt(nx*nx + ny*ny)
            if orb < 0.48:
                t = max(0, 1-orb/0.48)
                r = min(255, 45 + int(65*t))
                g = min(255, 65 + int(110*t))
                b = min(255, 170 + int(85*t))

            core = math.sqrt((nx+0.10)**2 + (ny+0.12)**2)
            if core < 0.13:
                r, g, b = 210, 225, 255

            row.extend((r, g, b, 255))
        rows.append(bytes(row))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))

    raw = b"".join(rows)
    data = (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">2I5B", size, size, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw)) +
            chunk(b"IEND", b""))

    with open(filename, "wb") as f:
        f.write(data)

png_icon(192, "icons/icon-192.png")
png_icon(512, "icons/icon-512.png")
print("Marion AI icons created.")
