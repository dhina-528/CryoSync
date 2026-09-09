from PIL import Image, ImageDraw

def create_default_avatar():
    img = Image.new('RGB', (150, 150), color='#737373')
    d = ImageDraw.Draw(img)
    d.text((35, 60), "No Image", fill=(255, 255, 255))
    img.save('app/static/profile_pics/default_avatar.png')

if __name__ == "__main__":
    create_default_avatar()
