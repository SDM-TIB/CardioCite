# /// script
# requires-python = ">=3.10"
# dependencies = ["openpyxl==3.1.5", "pillow==12.1.1"]
# ///
"""Run with uv run heatmap.py. Install Liberation Sans Regular and Bold first."""
from pathlib import Path
from collections import defaultdict
from openpyxl import load_workbook
from PIL import Image, ImageFont, ImageDraw, ImageColor

ROOT = Path(__file__).resolve().parent
MODELS = ("Qwen4-35B-A3B", "LFM3-VL-2B", "Inkling 2 Mini", "6.3 Astra")
METHODS = ("Raw", "Text RAG", "CardioCite")
S = 8
INK, MUTED = "#112d49", "#465f77"
PALETTE = ("f6f9fc c0daed 71b2d5 2065a6 0e356b", "f5faf7 bce3cc 70bd97 12754e 00462f")


def read_answers():
    workbook = load_workbook(ROOT / "AnswerCorrectness.xlsx", read_only=True, data_only=True)
    scores = defaultdict(list)
    questions = defaultdict(set)
    for method in METHODS:
        rows = workbook[method].values
        if next(rows) != ("Model", "Complex", "Question", "Model Answer", "Correct"):
            raise ValueError(f"Unexpected columns in {method}")
        for model, complex_, question, _, correct in rows:
            if model not in MODELS or complex_ not in ("Yes", "No") or correct not in ("Yes", "No"):
                raise ValueError(f"Invalid record in {method} for {model}")
            key = model, method, complex_
            if not question or question in questions[key]:
                raise ValueError(f"Missing or duplicate question in {key}")
            questions[key].add(question)
            scores[key].append(correct == "Yes")
    workbook.close()
    for group in ("Yes", "No"):
        reference = questions[MODELS[0], METHODS[0], group]
        if not reference or any(questions[m,t,group] != reference for m in MODELS for t in METHODS):
            raise ValueError(f"Inconsistent question sets for Complex={group}")
    return scores


def color(value, group):
    stops = list(zip((0, .4, .7, .9, 1), [ImageColor.getrgb("#"+c) for c in PALETTE[group].split()]))
    for (lo, a), (hi, b) in zip(stops, stops[1:]):
        if value <= hi:
            return tuple(round(x+(y-x)*(value-lo)/(hi-lo)) for x,y in zip(a,b))


def landscape(scores):
    image = Image.new("RGB", (480*S, 220*S), "white")
    draw = ImageDraw.Draw(image)

    def text(x, y, label, size, bold=True, c="#101820", a="mm"):
        filename = "LiberationSans-" + ("Bold" if bold else "Regular") + ".ttf"
        path = Path("/usr/share/fonts/truetype/liberation") / filename
        font = ImageFont.truetype(str(path) if path.exists() else filename, round(size*S))
        draw.text((round(x*S), round(y*S)), label, font=font, anchor=a, fill=c)

    def rect(x, y, width, height, fill):
        draw.rectangle((x*S, y*S, (x+width)*S-1, (y+height)*S-1), fill=fill)

    text(6,18,"Correctness (%)",13.5,c=INK,a="lm")
    text(6,46,"0",10,False,MUTED,"lm")
    text(105,46,"100",10,False,MUTED,"rm")
    for j,(group,title) in enumerate((("Yes","Complex"),("No","Non-complex"))):
        for p in range(64*S):
            top = (41+6*j)*S
            draw.line(((18*S+p,top),(18*S+p,top+4*S-1)),fill=color(p/(64*S-1),j))
        n = len(scores[MODELS[0],METHODS[0],group])
        x = 116+j*184
        offset = 6 if j else 20
        text(x+offset,18,title,15,c=color(1,j),a="lm")
        text(x+175-offset,18,f"n = {n}",12,False,MUTED,"rm")
        rect(x,31,175,1,color(.62,j))
        for k,method in enumerate(METHODS):
            left = x + (0,47,108)[k]
            width = (45,59,67)[k]
            text(left+width/2,46,method,12,c=MUTED)
            for i,model in enumerate(MODELS):
                y = 60+i*39
                if j == k == 0:
                    text(6,y+18,model,12.5,a="lm",c=INK)
                    if i < 3:
                        rect(6,y+37,100,.75,"#d7e2eb")
                fraction = sum(scores[model,method,group])/n
                rect(left,y,width,37,color(fraction,j))
                text(left+width/2,y+18,f"{100*fraction:.1f}",14.5,True,
                     "white" if fraction > .83 else "#0a2945")
    return image


if __name__ == "__main__":
    landscape(read_answers()).save(ROOT / "heatmap.png", dpi=(600,600))
