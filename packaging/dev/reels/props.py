"""Photograph the objects a reel stands on its shapes (agentos/ui/assets/reel/props).

Poly Haven's photo-scanned models are CC0. Each one here is fetched once, stood in one studio light in a headless
Chromium and saved as a cut-out (webp with a clear background), so every reel has real objects at once and offline.
Generated and checked in, like the UI bundle: change the list, run this, look at the sheet it writes.

    python packaging/dev/reels/props.py --work DIR [names…]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from agentos import stagemodels as sm  # noqa: E402

OUT = ROOT / "agentos/ui/assets/reel/props"
SIZE = 760

# our name: (Poly Haven id, how far round it is turned in degrees, how far above it the eye is, the words it answers to,
#            and for a set of things, which one of them)
PROPS = {
    "camera": ("Camera_01", 28, 12, "camera photo photograph photographer picture shoot lens instagram snap"),
    "film": ("vintage_video_camera", 35, 10, "film movie video reel cinema record director footage youtube episode"),
    "projector": ("filmstrip_projector_8mm", 35, 14, "projector screening show slideshow presentation"),
    "clock": ("alarm_clock_01", 20, 8, "clock time hour minute morning wake early late alarm deadline schedule daily"),
    "watch": ("vintage_pocket_watch", 10, 24, "watch second moment patience old age"),
    "wristwatch": ("digital_wrist_watch", 30, 28, "wristwatch smartwatch tracker"),
    "mantel": ("mantel_clock_01", 22, 10, "century history past tradition antique"),
    "bulb": ("lightbulb_01", 15, 6, "idea bulb light bright think invent thought insight electricity"),
    "glass": ("magnifying_glass_01", 25, 38, "search find look research detail inspect investigate study question analyse audit check"),
    "megaphone": ("Megaphone_01", 40, 12, "announce loud news marketing campaign tell voice shout launch audience promote advertising speak email message send invite newsletter"),
    "till": ("CashRegister_01", 32, 16, "money sale sales shop store price cash pay paid buy sell revenue income customer spend cost checkout till"),
    "chest": ("treasure_chest", 32, 18, "treasure save savings wealth rich gold fund reserve profit value invest investment asset"),
    "laptop": ("classic_laptop", 32, 20, "laptop computer software code program app website online internet work remote digital type"),
    "phone": ("korean_public_payphone_01", 25, 8, "phone call telephone ring contact"),
    "television": ("Television_01", 28, 10, "television tv watch screen broadcast series"),
    "radio": ("boombox", 28, 12, "music song radio sound listen play beat dance podcast audio"),
    "cassette": ("portable_cassette_player", 30, 22, "tape walkman album playlist"),
    "ukulele": ("Ukulele_01", 25, 10, "guitar instrument musician band concert"),
    "gamepad": ("gamepad", 25, 38, "game gaming player console"),
    "football": ("football", 20, 12, "football soccer match goal team sport world cup", -1),
    "baseball": ("baseball_01", 20, 12, "ball baseball pitch cricket"),
    "target": ("dartboard", 18, 4, "target aim focus accurate hit bullseye objective"),
    "chess": ("chess_set", 32, 30, "chess strategy plan move opponent compete competition rival tactic decide decision"),
    "ladder": ("wooden_ladder", 25, 8, "ladder climb grow growth rise step career promotion higher up"),
    "toolbox": ("metal_toolbox", 32, 20, "tools toolbox fix repair maintain kit build"),
    "hammer": ("wooden_hammer_01", 30, 30, "hammer make craft law judge court"),
    "sledge": ("sledgehammer_01", 28, 20, "break smash strong force power demolish"),
    "wrench": ("adjustable_wrench", 25, 38, "wrench adjust engineer mechanic tighten"),
    "saw": ("handsaw_wood", 25, 32, "saw cut trim shorten carpenter"),
    "tape": ("measuring_tape_01", 30, 24, "measure size length metric distance track progress"),
    "box": ("cardboard_box_01", 32, 22, "box parcel package delivery deliver order ship shipping product post move mail letter"),
    "truck": ("hand_truck", 30, 10, "carry load logistics warehouse supply stock"),
    "basket": ("wicker_basket_01", 28, 24, "basket collect gather picnic grocery groceries"),
    "suitcase": ("vintage_suitcase", 28, 12, "travel trip holiday suitcase luggage journey tourist visit abroad pack leave postcard", "0-.5"),
    "compass": ("seadogs_compass", 25, 34, "compass direction guide navigate explore north way find lost"),
    "ship": ("dutch_ship_large_01", 40, 8, "ship sea ocean sail voyage trade port boat navy discover"),
    "binoculars": ("vintage_binocular", 30, 26, "future watch forecast ahead lookout see spot bird vision"),
    "books": ("book_encyclopedia_set_01", 28, 14, "book books read learn knowledge library story write writer school study author novel course education"),
    "clipboard": ("clipboard", 22, 36, "clipboard report form survey checklist document paper contract rule policy note notes write remember reminder draft"),
    "chalkboard": ("standing_chalkboard_01", 22, 6, "teach teacher lesson class explain board menu"),
    "desk": ("SchoolDesk_01", 32, 16, "desk student pupil exam homework office"),
    "microscope": ("vintage_microscope", 30, 10, "science microscope laboratory lab cell biology test experiment virus chemistry formula chemical reaction medicine drug"),
    "circuit": ("circuit_board", 30, 40, "chip circuit technology hardware ai artificial intelligence robot data machine model processor electronics"),
    "spacecraft": ("vintage_spacecraft_instrument", 28, 14, "spacecraft instrument control cockpit pilot"),
    "moonrock": ("moon_rock_01", 25, 12, "moon space rock asteroid planet nasa astronaut mars star"),
    "searchlight": ("portable_searchlight", 34, 10, "spotlight attention famous stage theatre performance"),
    "lantern": ("Lantern_01", 20, 8, "lantern night dark light camp hope lamp"),
    "oillamp": ("vintage_oil_lamp", 20, 8, "flame oil fuel burn lamp"),
    "streetlamp": ("street_lamp_01", 0, 4, "street city town road night paris london neighbourhood walk"),
    "candle": ("brass_candleholders", 24, 12, "candle dinner ritual prayer memory", -1),
    "plant": ("potted_plant_01", 20, 8, "plant grow green leaf nature garden growth health calm seedling young start begin beginning new small first sapling flower spring seed tree forest wood climate"),
    "watering": ("watering_can_metal_01", 30, 14, "water rain nurture care watering garden drought"),
    "bucket": ("wooden_bucket_01", 25, 18, "bucket fill empty leak well"),
    "barrel": ("wine_barrel_01", 25, 10, "barrel oil stock store crude beer whisky"),
    "wine": ("wine_bottles_01", 20, 6, "wine bottle drink party bar toast", "0.2-.45"),
    "tea": ("tea_set_01", 28, 24, "tea cup chai drink break café cafe coffee", "0-.26"),
    "coffeecart": ("CoffeeCart_01", 32, 10, "coffee stall cart street vendor market"),
    "croissant": ("croissant", 30, 28, "croissant breakfast bakery bake bread pastry"),
    "cake": ("strawberry_chocolate_cake", 28, 24, "cake birthday dessert sweet sugar anniversary"),
    "apple": ("food_apple_01", 20, 14, "apple fruit healthy diet eat food nutrition"),
    "avocado": ("food_avocado_01", 25, 22, "avocado toast vegan salad"),
    "lemon": ("lemon", 25, 20, "lemon sour fresh juice"),
    "bananas": ("bananas", 25, 24, "banana bananas monkey", -1),
    "pan": ("brass_pan_01", 30, 30, "cook cooking kitchen chef recipe pan meal lunch"),
    "pot": ("brass_pot_01", 25, 14, "pot stew boil curry soup simmer"),
    "bowl": ("wooden_bowl_01", 20, 26, "bowl rice noodles eat hungry"),
    "armchair": ("ArmChair_01", 30, 12, "chair rest sit comfort relax home retire interior furniture"),
    "stool": ("folding_wooden_stool", 28, 14, "seat director wait audition"),
    "sofa": ("Sofa_01", 28, 14, "sofa couch living friends family evening"),
    "bed": ("GothicBed_01", 32, 18, "bed sleep dream tired night hotel stay room"),
    "mirror": ("ornate_mirror_01", 12, 2, "mirror self reflect reflection beauty identity look face"),
    "frame": ("fancy_picture_frame_01", 12, 2, "art painting artist museum gallery frame portrait design"),
    "spectacles": ("round_spectacles", 25, 22, "glasses see clear eyes sight clever expert"),
    "bust": ("marble_bust_01", 24, 4, "person human philosopher rome greek leader wisdom mind brain statue"),
    "horse": ("horse_statue_01", 40, 6, "horse run race speed wild fast"),
    "lion": ("lion_head", 24, 4, "lion brave king courage bold"),
    "elephant": ("carved_wooden_elephant", 38, 8, "elephant india big memory huge"),
    "whale": ("bronze_whale_statue", 35, 10, "whale giant marine deep"),
    "duck": ("rubber_duck_toy", 30, 12, "duck bath toy child children kids funny play fun baby"),
    "gnome": ("garden_gnome", 20, 6, "gnome silly neighbour"),
    "medical": ("medical_box", 30, 20, "health medical doctor hospital nurse ill sick patient emergency safe first aid"),
    "wheelchair": ("wheelchair_01", 32, 12, "disability access accessible injury"),
    "lifebuoy": ("lifebuoy", 18, 8, "help rescue support save safety swim insurance"),
    "warning": ("WetFloorSign_01", 24, 8, "warning careful danger risk mistake slip caution avoid wrong"),
    "barrier": ("concrete_road_barrier", 34, 14, "stop block barrier limit problem obstacle stuck ban"),
    "extinguisher": ("korean_fire_extinguisher_01", 20, 8, "extinguisher crisis urgent emergency"),
    "guard": ("security_camera_01", 34, 0, "security privacy watch surveillance protect spy password secure"),
    "gate": ("large_iron_gate", 14, 4, "gate door open enter opportunity close closed access"),
    "shield": ("kite_shield", 20, 4, "shield defend protect defence guard armour"),
    "katana": ("antique_katana_01", 20, 30, "sword sharp samurai fight battle"),
    "cannon": ("cannon_01", 36, 10, "cannon war attack army conflict"),
    "trash": ("metal_trash_can", 24, 14, "waste trash rubbish delete throw discard bad garbage", "0-.5"),
    "jerrycan": ("metal_jerrycan", 28, 12, "fuel petrol gas energy tank"),
    "generator": ("portable_generator", 32, 14, "energy power generator engine motor grid network"),
    "wheel": ("old_tyre", 30, 14, "wheel tyre car drive road vehicle truck traffic"),
    "stapler": ("vintage_stapler", 30, 22, "stapler bureaucracy admin paperwork"),
    "transmitter": ("vintage_radio_transceiver", 28, 12, "signal transmit connect connection network communication"),
    "cutters": ("bolt_cutters_01", 25, 38, "cut cancel reduce less remove quit"),
    "spinning": ("spinning_wheel_01", 32, 8, "spin wheel thread cloth fabric textile weave"),
    "hat": ("fishermans_hat", 25, 18, "hat summer sun beach wear clothes fashion"),
    "boots": ("rubber_boots", 28, 12, "boots walk shoes hike farm farmer mud steps", 0),
    "lounge": ("mid_century_lounge_chair", 30, 12, "modern lounge design studio"),
    "trophy": ("brass_goblets", 22, 12, "cup trophy win winner award champion prize best success victory", 0),
    "sprayer": ("spray_paint_bottles", 24, 10, "paint colour color creative graffiti"),
    "crate": ("wooden_crate_01", 32, 20, "crate goods cargo export import"),
}

PAGE = """<!doctype html><body style="margin:0"><script type="module">
const three=URL.createObjectURL(new Blob([await(await fetch('/three.js')).text()],{type:'text/javascript'}));
const sub=async(u,m)=>{let t=await(await fetch(u)).text();for(const k in m)t=t.split(k).join(m[k]);return URL.createObjectURL(new Blob([t],{type:'text/javascript'}))};
const q="'"+three+"'";const buf=await sub('/buf.js',{"'three'":q,"'../three.module.min.js'":q});
const T=await import(three),{GLTFLoader}=await import(await sub('/gltf.js',{"'../three.module.min.js'":q,"'three'":q,"'./BufferGeometryUtils.js'":"'"+buf+"'","'../utils/BufferGeometryUtils.js'":"'"+buf+"'"}));
const N=%d,R=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});R.setSize(N*1.5,N*1.5,false);R.setPixelRatio(1);R.toneMapping=T.ACESFilmicToneMapping;R.toneMappingExposure=1.12;R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;
// a photographer's room: one big soft window on the left, a strip on the right, a dim floor
const room=new T.Scene();room.background=new T.Color(.10,.10,.11);const pan=(w,h,c,p)=>{const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({color:new T.Color(c,c,c*.98),side:T.DoubleSide}));m.position.set(...p);m.lookAt(0,0,0);room.add(m)};
pan(7,7,9,[-6,5,4]);pan(2,8,6,[7,2,1]);pan(6,3,4,[0,8,-1]);pan(14,14,.34,[0,-6,0]);pan(5,5,1.0,[2,1,9]);
const env=new T.PMREMGenerator(R).fromScene(room,.03).texture;
window.shoot=async(url,turn,up,only)=>{const g=(await new GLTFLoader().loadAsync(url)).scene,S=new T.Scene();let L=g.children;while(L.length===1&&L[0].children.length>1)L=L[0].children;window.KIDS=L.length;if(typeof only==='string'){g.updateMatrixWorld(true);const all=new T.Box3().setFromObject(g),lo=all.min.x,w=all.max.x-lo,[a,b]=only.split('-').map(Number),out=[];g.traverse(o=>{if(o.isMesh){const c=new T.Box3().setFromObject(o).getCenter(new T.Vector3()).x,u=(c-lo)/w;if(u<a||u>b)out.push(o)}});out.forEach(o=>o.removeFromParent())}else if(only!=null){const k=[...L],y=k.at(only);k.forEach(c=>{if(c!==y)c.removeFromParent()})}S.environment=env;S.environmentIntensity=.95;
 g.traverse(o=>{if(o.isMesh){o.castShadow=o.receiveShadow=true;const m=o.material,see=/glass|lense/i.test(m.name)&&!/magnifying_glass_01$/.test(m.name)&&(m.transparent||m.transmission>0);if(see){Object.assign(m,{transparent:true,opacity:.16,transmission:0,color:new T.Color('#e9f0f2'),map:null,roughness:.04,metalness:0,envMapIntensity:2.6,depthWrite:false});o.castShadow=false}for(const k of['map','normalMap','roughnessMap','metalnessMap'])if(m&&m[k])m[k].anisotropy=8}});
 const b=new T.Box3().setFromObject(g),c=b.getCenter(new T.Vector3()),s=b.getSize(new T.Vector3()).length();g.position.sub(c);const P=new T.Group();P.add(g);P.rotation.y=-turn*Math.PI/180;P.scale.setScalar(2/s);S.add(P);
 const k=new T.DirectionalLight(0xfff4e4,2.6);k.position.set(-3,4.2,3.4);k.castShadow=true;k.shadow.mapSize.set(2048,2048);Object.assign(k.shadow.camera,{left:-1.3,right:1.3,top:1.3,bottom:-1.3,near:1,far:10});k.shadow.bias=-.0006;k.shadow.normalBias=.01;k.shadow.radius=5;S.add(k);const e=new T.DirectionalLight(0xdfe9ff,1.1);e.position.set(4,1.5,-3);S.add(e);
 const C=new T.PerspectiveCamera(16,1,.1,50),a=up*Math.PI/180;C.position.set(0,Math.sin(a)*8.4,Math.cos(a)*8.4);C.lookAt(0,0,0);R.render(S,C);
 const cv=document.createElement('canvas');cv.width=cv.height=N*1.5;const x=cv.getContext('2d');x.drawImage(R.domElement,0,0);const d=x.getImageData(0,0,cv.width,cv.height).data;let X0=1e9,X1=0,Y0=1e9,Y1=0;for(let y=0;y<cv.height;y++)for(let i=0;i<cv.width;i++)if(d[(y*cv.width+i)*4+3]>12){X0=Math.min(X0,i);X1=Math.max(X1,i);Y0=Math.min(Y0,y);Y1=Math.max(Y1,y)}
 if(X1<=X0)return null;const w=X1-X0+1,h=Y1-Y0+1,z=Math.min(1,N/Math.max(w,h)),o=document.createElement('canvas');o.width=Math.round(w*z);o.height=Math.round(h*z);const y=o.getContext('2d');y.imageSmoothingQuality='high';y.drawImage(cv,X0,Y0,w,h,0,0,o.width,o.height);return{w:o.width,h:o.height,url:o.toDataURL('image/webp',.84)}};
window.READY=1;</script>""" % SIZE


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("names", nargs="*")
    a = ap.parse_args()
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    idx = await sm.index(work)
    todo = {k: v for k, v in PROPS.items() if not a.names or k in a.names}
    gate = asyncio.Semaphore(8)

    async def get(aid):
        async with gate:
            return sm.kept(work, aid) or await sm.fetch(work, aid, idx[aid]) if aid in idx else None
    kept = dict(zip(todo, await asyncio.gather(*(get(v[0]) for v in todo.values()))))
    print("not kept:", [k for k, v in kept.items() if not v])
    ui = ROOT / "agentos/ui/assets"
    from playwright.async_api import async_playwright
    import base64
    meta = json.loads((OUT / "props.json").read_text()) if (OUT / "props.json").exists() else {}

    async def serve(route):
        p = route.request.url.split("8/", 1)[1] if "8/" in route.request.url else ""
        p = p.split("?")[0]
        fixed = {"": None, "three.js": ui / "three.module.min.js", "gltf.js": ui / "three-addons/GLTFLoader.js",
                 "buf.js": ui / "three-addons/BufferGeometryUtils.js"}
        if p == "":
            return await route.fulfill(body=PAGE, content_type="text/html")
        f = fixed.get(p) or work / p
        if not f.is_file():
            return await route.fulfill(status=404)
        await route.fulfill(body=f.read_bytes(), content_type="text/javascript" if f.suffix == ".js" else sm.TYPES.get(f.suffix, "application/octet-stream"))
    async with async_playwright() as pw:
        br = await pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])

        async def some(names):
            pg = await br.new_page()
            await pg.route("**/*", serve)
            await pg.goto("http://127.0.0.8/")
            await pg.wait_for_function("window.READY")
            for n in names:
                k = kept[n]
                if not k:
                    continue
                aid, turn, up, words, *only = todo[n]
                main_ = next(iter((work / aid).glob("*.gltf")), None)
                try:
                    r = await pg.evaluate("a=>shoot(...a)", [f"/{aid}/{main_.name}", turn, up, only[0] if only else None])
                except Exception as e:  # noqa: BLE001
                    print("no", n, str(e)[:140])
                    continue
                if not r:
                    print("empty", n)
                    continue
                (OUT / f"{n}.webp").write_bytes(base64.b64decode(r["url"].split(",")[1]))
                meta[n] = {"w": r["w"], "h": r["h"], "words": words, "from": aid, "by": k.get("credit") or ""}
            await pg.close()
        L = list(todo)
        await asyncio.gather(*(some(L[i::3]) for i in range(3)))
        await br.close()
    for f in OUT.glob("*.webp"):
        if f.stem not in PROPS:
            f.unlink()
            meta.pop(f.stem, None)
    (OUT / "props.json").write_text(json.dumps(dict(sorted(meta.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(len(meta), "objects", sum(f.stat().st_size for f in OUT.glob("*.webp")) // 1024, "kB")


if __name__ == "__main__":
    asyncio.run(main())
