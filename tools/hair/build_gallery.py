"""Build the standalone comparison sheet without JavaScript or external image loads."""
from pathlib import Path
from base64 import b64encode

def build(folder):
    template = Path(__file__).with_name("hair_gallery.html").read_text(encoding="utf8")
    names = ["Twin spirals","Loose layers","Side ponytail","Rounded bob","Wolf cut","Straight with bangs","Short layers","Twin braids","High twin tails","Buzz"]
    men = ["Storm quiff","Ember spikes","Deep side sweep","Curtain cut","Razor shag","Wild mullet","High knot","Half ponytail","Long waves","Tied locs"]
    html = template.split("<header>")[0] + """
<style>
main{grid-template-columns:repeat(4,minmax(0,1fr));gap:clamp(4px,1vw,16px)}
figcaption{font-size:clamp(10px,1.3vw,16px);padding:8px}
input{margin:16px 6px 18px 12px;accent-color:#f4a2ac}
label{cursor:pointer}
figure img{display:none;cursor:default}
#front:checked~main .front,#side:checked~main .side,#back:checked~main .back{display:block}
#before:not(:checked)~main .old,#before:checked~main .new{display:none}
</style><h1>Make Alive · Hair roster</h1>
<input id="front" type="radio" name="angle" checked><label for="front">Front</label>
<input id="side" type="radio" name="angle"><label for="side">Three-quarter</label>
<input id="back" type="radio" name="angle"><label for="back">Back</label>
<input id="before" type="checkbox"><label for="before">Previous female pass</label><main>"""
    for index,name in enumerate(men+names):
        male = index < 10
        n = index%10+1
        stem = f"m{n}" if male else str(n) if n<10 else "buzz"
        html += "<figure>"
        for version,prefix in ([("male","")] if male else [("new",""),("old","before/")]):
            for angle,az in [("front",0),("side",-40),("back",145)]:
                path = folder / prefix / f"{stem}_{az}.png"
                data = b64encode(path.read_bytes()).decode()
                html += f'<img class="{version} {angle}" alt="{name}" src="data:image/png;base64,{data}">'
        html += f"<figcaption>{name}<span>{'M' if male else 'F'}{n:02}</span></figcaption></figure>"
    (folder/"index.html").write_text(html+"</main>",encoding="utf8")

if __name__ == "__main__":
    build(Path(__file__).resolve().parents[2]/"library/gated/S109/reference")
