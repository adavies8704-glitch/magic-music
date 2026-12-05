from PIL import Image, ImageDraw, ImageFont

SIZE = 512
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# Rounded gradient-ish background (purple -> magenta)
bg = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
bd = ImageDraw.Draw(bg)
for y in range(SIZE):
    t = y / SIZE
    r = int(124 + (214 - 124) * t)
    g = int(58 + (51 - 58) * t)
    b = int(237 + (170 - 237) * t)
    bd.line([(0, y), (SIZE, y)], fill=(r, g, b, 255))
mask = Image.new("L", (SIZE, SIZE), 0)
md = ImageDraw.Draw(mask)
md.rounded_rectangle([16, 16, SIZE - 16, SIZE - 16], radius=110, fill=255)
img.paste(bg, (0, 0), mask)

d = ImageDraw.Draw(img)

# Music note (eighth note) in white
note_color = (255, 255, 255, 255)
# note head (ellipse)
d.ellipse([150, 300, 270, 400], fill=note_color)
# stem
d.rectangle([258, 150, 282, 360], fill=note_color)
# flag
d.polygon([(282, 150), (360, 190), (360, 250), (282, 215)], fill=note_color)

# Sparkles
def sparkle(cx, cy, s):
    d.polygon([(cx, cy - s), (cx + s * 0.28, cy - s * 0.28), (cx + s, cy),
               (cx + s * 0.28, cy + s * 0.28), (cx, cy + s),
               (cx - s * 0.28, cy + s * 0.28), (cx - s, cy),
               (cx - s * 0.28, cy - s * 0.28)], fill=(255, 255, 255, 235))

sparkle(380, 150, 46)
sparkle(150, 150, 26)
sparkle(400, 330, 22)

img.save("logo.png")
# ICO with multiple sizes
img.save("logo.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("logo.png and logo.ico written")