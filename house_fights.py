"""Joseph's Dec 22 list of house fights, each on the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out),
level 2 unless a line says otherwise, each started fresh (full HP, slots and Lay on Hands, one potion each). Prints one line per fight.
python3 house_fights.py [--fights 2000]"""
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import engine
PARTY_HP = lambda level: sum(u.max for u in engine.party(level, ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"]))
HERE = os.path.dirname(os.path.abspath(__file__))

def sim(folder, name):
    sys.path.insert(0, os.path.join(HERE, folder))
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, folder, name + ".py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

FIGHTS = [("Gallery: warden + 4 death's heads", "gallery", "gallery", {}),
          ("Wine Cellar: 3 gremishkas (first time)", "gremlins", "gremlins", {"count": 3, "returns": 0}),
          ("Wine Cellar: 3 gremishkas (back stronger once)", "gremlins", "gremlins", {"count": 3, "returns": 1}),
          ("Family Room: 4 ghouls, two at a time", "ghouls", "ghouls", {}),
          ("Family Room: 4 ghouls, one in as each drops", "ghouls", "ghouls", {"waves": "trickle"}),
          ("Kitchen: Mother Scullery", "scullery", "scullery", {}),
          ("Amethyst Cavity: banshee, belladonna out", "banshee", "banshee", {"place": "cavity", "belladonna": True}),
          ("Amethyst Cavity: banshee, belladonna put away", "banshee", "banshee", {"place": "cavity", "belladonna": False}),
          ("Children's Bedroom: 4 angry spirits (specters, a guess), level 3", "spirits", "spirits", {"level": 3}),
          ("Children's Bedroom: 4 angry spirits (specters, a guess), level 2", "spirits", "spirits", {"level": 2}),
          ("Grounds: Iago at full HP", "iago", "iago", {}),
          ("Grounds: Iago gasping (half HP)", "iago", "iago", {"gasping": True})]

def line(name, r, level=2):
    n = r["fights"]; per = lambda k: r["used_" + k] / n
    return (f"{name}: win {100 * r['win'] / n:.0f}% (loss {100 * r['loss'] / n:.0f}%, timeout {100 * r['timeout'] / n:.0f}%), "
            f"{r['pc_deaths'] / n:.2f} deaths a fight, {r['avg_rounds_to_win']} rounds to win, HP lost {r['avg_pc_hp_lost']} of {PARTY_HP(level)}, "
            f"slots {per('slots'):.1f} of {r['had_slots'] / n:.0f}, Lay on Hands {per('loh'):.1f} of {r['had_loh'] / n:.0f}, "
            f"potions {per('potion'):.2f} of {r['had_potion'] / n:.0f}, ki {per('ki'):.1f} of {r['had_ki'] / n:.0f}, "
            f"sorcery points {per('sp'):.1f} of {r['had_sp'] / n:.0f}, a PC down at the end in {100 * r['fights_with_a_pc_down'] / n:.0f}%"
            + (f", she fled {100 * r.get('fled', 0) / n:.0f}%" if "fled" in r else ""))

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--fights") + 1]) if "--fights" in sys.argv else 2000
    for name, folder, mod, over in FIGHTS:
        print(line(name, sim(folder, mod).batch(over, n), over.get("level", 2)))
