"""For QA, show native captures in a single ungraded contact sheet."""
from pathlib import Path
from PIL import Image, ImageDraw
import sys, math
width=int(sys.argv[1])
cols=int(sys.argv[2])
out=Path(sys.argv[3])
paths=[Path(x) for x in sys.argv[4:]]
height=round(width*9/16)
sheet=Image.new("RGB",(width*cols,(height+20)*math.ceil(len(paths)/cols)),(10,17,23))
for i,path in enumerate(paths):
 with Image.open(path) as img:
  img.thumbnail((width,height),Image.Resampling.LANCZOS)
  x=(i%cols)*width; y=(i//cols)*(height+20)
  sheet.paste(img, (x+(width-img.width)//2,y+(height-img.height)//2))
  ImageDraw.Draw(sheet).text((x+6,y+height+2),str(i+1)+"  "+path.stem,fill=(232,222,194))
sheet.save(out,quality=94)
