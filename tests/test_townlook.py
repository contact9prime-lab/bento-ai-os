"""How the Town looks (24tb-townlook.js): surfaces, water, air and weather. The town may look as
real as it likes, but a thing that moves because of work moves only because of work, weather is
never news, and a screen with no graphics card pays nothing for any of it."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src" / "js"
LOOK = (JS / "24tb-townlook.js").read_text()


def _node(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here")
    r = subprocess.run([node, "-e", script, str(JS / "24tb-townlook.js")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_weather_by_itself_is_never_rain_or_snow_and_a_choice_is_kept():
    out = _node(r"""
      const fs=require('fs'),vm=require('vm');const st={};
      let D=0,H=12;class FD extends Date{constructor(){super(Date.UTC(2026,0,1)+D*864e5)}}
      const c={console,Math,Date:FD,localStorage:{getItem:k=>st[k]||null},islHour:()=>H,OF3:{},ISL:{},OFFICE:{},
        islHash:(a,b)=>{let x=Math.sin(a*127.1+b*311.7)*43758.5453;return x-Math.floor(x)}};
      vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);
      const seen={};for(D=0;D<365;D++)for(H=0;H<24;H+=2)seen[c.islWeather()]=(seen[c.islWeather()]||0)+1;
      st['island.weather']='snow';const kept=c.islWeather();st['island.weather']='hail';const bad=c.islWeather();
      const w=Object.keys(vm.runInContext('ISL_WX',c)).filter(k=>k!=='auto').map(k=>c.islWeatherWants(k));
      console.log(JSON.stringify({seen,kept,bad,all:w.every(x=>x&&['cloud','rain','snow','mist','wind'].every(k=>x[k]>=0&&x[k]<=1))}))
    """)
    assert set(out["seen"]) == {"clear", "cloudy", "mist"}
    assert out["seen"]["clear"] > out["seen"]["cloudy"] > out["seen"]["mist"]
    assert out["kept"] == "snow" and out["bad"] in {"clear", "cloudy", "mist"} and out["all"]


def test_smoke_is_somebody_at_work():
    i = LOOK.index("const busy={};Object.values(OFFICE.people")
    assert "if(p.busy&&p.room)" in LOOK[i:i + 200] and "F.chims.filter(h=>h.room&&busy[" in LOOK[i:i + 400]


def test_every_kind_of_surface_the_town_names_is_one_it_can_draw():
    kinds = set(re.findall(r"(\w+):\d", LOOK[LOOK.index("var ISL_K={"):].split("}", 1)[0]))
    used = set(re.findall(r"ISL_K\.(\w+)", LOOK + (JS / "24t-island.js").read_text()))
    assert used and used <= kinds, used - kinds


def test_a_screen_with_no_graphics_card_keeps_the_plain_drawing():
    """Measured: the new surfaces took a software-drawn frame from 112 to 273 ms."""
    isl = (JS / "24t-island.js").read_text()
    assert "OF3.hq" in LOOK and "islWaterLite" in LOOK + isl
    assert re.search(r"function islSurface\([^)]*\)\{[^\n]*\n?[^\n]*OF3\.hq", LOOK), "plain unless a card draws it"


def test_nothing_in_the_look_decides_anything():
    """It reads the office and draws. It never moves a person, calls the server or keeps a list."""
    assert "fetch(" not in LOOK and "apiJSON" not in LOOK and "OFFICE.people[" not in LOOK
