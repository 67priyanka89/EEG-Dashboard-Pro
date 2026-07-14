from PIL import Image, ImageDraw, ImageFont
import os

img = Image.new("RGBA", (256, 256), (15, 23, 42, 255))
draw = ImageDraw.Draw(img)

# Blue circle background
draw.ellipse([20, 20, 236, 236], fill=(37, 99, 235, 255))

# Lightning bolt symbol
points = [(128, 40), (80, 140), (118, 140), (90, 216), (176, 100), (138, 100), (168, 40)]
draw.polygon(points, fill=(250, 204, 21, 255))

img.save("icon.ico", format="ICO", sizes=[(256,256),(128,128),(64,64),(32,32),(16,16)])
print("icon.ico created")