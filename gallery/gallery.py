"""The first warden and the four gnashing death's heads in the Gallery (Room 4) vs the level-2
party, on the general engine (../lib/engine.py through ../lib/haunts.py). The older
peryton/gallery.py ran this room as part of the peryton chase; this one is the Gallery fight on its
own.
python3 gallery.py --log --seed 7          one fight, blow by blow
python3 gallery.py --fights 2000           counts over many fights
python3 gallery.py '{"heads": 0}'          the warden alone
Stat blocks: ../lib/monsters/first_warden.json, gnashing_deaths_head.json."""

import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts, house

SCENE = dict(
    party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    level=2,  # Fauna out, as in the other sims
    heads=3,
    warden=True,  # Joseph, Dec 23: three heads (the docs say four)
    heads_share_squares=True,
    warden_ray=True,  # Joseph, Dec 22
    # Joseph, Dec 22: False Object on the heads and the warden, as in the bedroom fight: the party
    hidden=True,
    # doesn't target one until it acts, and it has advantage on initiative
    warden_parts_hp=[
        12,
        12,
        17,
    ],  # Joseph, Dec 23: palm seal, forehead seal, crystal (None = the stat block's 3, 3, 8)
    # Joseph, Dec 22 and 23: they swing at its body (AC 11) until the first hit lands, which shows
    # them
    body_first=True,
    # it doesn't hurt it; then they go for the seals. That hit isn't turned aside (Dec 23): it
    # counts toward a stagger
    # Joseph, Dec 23: 10 damage to its body in a round (the stat block's "stagger") staggers it: it
    stagger=True,
    # loses its next attack, and its seals and crystal take double damage until the end of its next
    # turn
    # Joseph, Dec 22: G'Norma at the tower ward's harp: DC 14 Wis save or she's stuck playing it
    harp=True,
    harp_save_dc=14,
    harp_perform_dc=16,
    perform_bonus=7,
    pull_dc=12,
    pull_harper="if_cut",  # a character beside her may spend an action
    # on a DC 12 Str check to pull her away
    # Joseph, Dec 22: the warden if next to it, else whatever last attacked them, else the
    party_targets="threat",
    # nearest; "weakest" = the engine's old rule (fewest hit points)
    # heads: the character in their own square first, a caster first among equals
    caster_first=False,
    # as in the bedroom fight: the party loses its first turn ("2024": disadvantage on initiative;
    # None)
    surprise="2014",
    # the Gallery is a 2 x 2 main room plus a nook at (5,5) (5 squares). The fight starts when the
    # room is full (Joseph, Dec 22): the warden at the tower door (3,4), the party in the other four
    # squares, Iver in the hallway at the door*. They've come to play the harp for the tower ward,
    # so G'Norma and the harp are beside the warden at (3,5) (Joseph, Dec 22)
    party_at=[[4, 4], [4, 5], [3, 5], [5, 5], [5, 6]],
    warden_at=[3, 4],  # Thun, Blaze, G'Norma, Nokka, Iver
    heads_at=[[3, 4], [4, 4], [3, 5], [4, 5]],
)  # one in each corner of the main room (Joseph, Dec 22)


def room():
    """The Gallery and the hallway, with the wall between them: the door is the 5 ft around x = 5 on
    the Gallery's south wall (y = 6)*, so from the hallway you see into the room only through it."""
    g = grid.Grid(house.room("4"))
    g.cells |= grid.Grid(house.room("hallway")).cells
    g.furniture["wall west of the door"] = dict(
        name="wall west of the door", lo=(3, 5.99), hi=(4.49, 6.01)
    )
    g.furniture["wall east of the door"] = dict(
        name="wall east of the door", lo=(5.51, 5.99), hi=(6, 6.01)
    )
    return g


def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    foes = []
    if cfg["warden"]:
        w = engine.monster("first_warden", brain=haunts.warden, name="the warden")
        w.d["parts_left"] = [dict(p) for p in w.d["parts"]]
        for p, hp in zip(w.d["parts_left"], cfg["warden_parts_hp"] or []):
            p["hp"] = hp  # palm, forehead, crystal
        w.hp = w.max = sum(p["hp"] for p in w.d["parts_left"])
        w.ac = w.d["parts_left"][0]["ac"]
        w.d["two_handed"] = w.d["actions"][1]["damage"]
        w.d["immune_words"] = ("Vicious Mockery",)  # immune to psychic
        if cfg[
            "warden_ray"
        # Joseph, Dec 22: its crystal fires, scaled from the first golem's bolt against its sword
        ]:
            r = next(a for a in w.d["actions"] if a["name"] == "Crystal Ray")
            w.d["ray"] = dict(
                name=r["name"], hit=r["to_hit"], dmg=r["damage"], melee=False, magic=True, reach=5
            )
        if cfg["body_first"]:
            w.ac = w.d["ac"]
            w.d["aiming_body"] = True  # AC 11 until the first hit shows them it's no use
        w.d["hidden"] = cfg["hidden"]
        w.pos = tuple(cfg["warden_at"])
        foes.append(w)
    for i in range(cfg["heads"]):
        h = engine.monster("gnashing_deaths_head", brain=haunts.head, name=f"Death's head {i + 1}")
        b = h.d["actions"][0]
        h.d["weapon"] = dict(h.d["weapon"], dmg=f"{b['damage']}+{b['extra']}")
        h.d["shares_squares"] = cfg[
            "heads_share_squares"
        ]  # Tiny, in a tiny room: fly through and stop in a foe's square
        h.d["hidden"] = cfg["hidden"]
        h.pos = tuple(cfg["heads_at"][i])
        foes.append(h)
    for u, at in zip(pcs, cfg["party_at"]):
        u.pos = tuple(at)
    return pcs + foes, room()


class GalleryFight(haunts.HauntFight):
    def run(
        self,
    ):  # False Object: a head or the warden still sitting still has advantage on initiative
        sur = self.t.get("surprise")
        adv = lambda u: 1 if u.d.get("hidden") else (-1 if sur == "2024" and u.pc else 0)
        order = {id(u): -(self.d20(adv(u)) + u.init + u.init / 100) for u in self.units}
        self.units.sort(key=lambda u: order[id(u)])
        return self.run_sorted()

    def harp_start(self):
        """The harp's pull on G'Norma (Joseph, Dec 22): it's magic, so a DC 14 Wis save with
        advantage (Gnome Cunning). On a failure she's stuck playing it for the next minute (10 of
        her turns) and makes a DC 16 Performance check (+7) with advantage. If she fails that too,
        the strings cut her: 1d2 slashing on each of those turns. Playing isn't casting a spell.
        Dropping to 0 HP ends it*."""
        g = next((x for x in self.units if x.name == "G'Norma"), None)
        if not g or not self.t.get("harp"):
            return
        adv = 1 if "wis" in g.d.get("save_adv", []) else 0
        if self.save(g, "wis", self.t["harp_save_dc"], adv):
            self.log("   the harp tugs at G'Norma; she shakes it off")
            return
        g.d["harping"] = 10
        g.d["cut"] = self.d20(1) + self.t["perform_bonus"] < self.t["harp_perform_dc"]
        self.log(
            "   G'Norma fails and starts to play the harp:"
            f" {'she fumbles the song and the strings bite' if g.d['cut'] else 'she has the song'}"
        )

    def harp_turn(self, u):
        """True if u's turn went to the harp: G'Norma playing, or a friend beside her pulling her
        away."""
        g = next((x for x in self.units if x.name == "G'Norma" and x.d.get("harping")), None)
        if not g: return False  # noqa: E701  # pylint: disable=multiple-statements
        if u is g:
            if not u.up:
                u.d["harping"] = 0
                return False  # knocked out, she's no longer playing
            u.reacted = True
            u.d["harping"] -= 1
            self.log("   G'Norma plays the harp")
            if u.d["cut"]:
                self.hurt(u, self.roll("1d2"), "the harp strings")
            if u.d["harping"] == 0:
                self.log("   the minute is up: G'Norma lets go of the harp")
            return True
        pull = self.t.get(
            "pull_harper"
        )  # True: always; "if_cut": only if the strings are cutting her
        if not (pull and (pull is True or g.d["cut"]) and u.up and g.up and self.within(u, g, 1)):
            return False
        helpers = [x for x in self.friends_of(u) if x is not g and self.within(x, g, 1)]
        if u is not max(helpers, key=lambda x: x.d["abilities"]["str"]):
            return False
        mod = (u.d["abilities"]["str"] - 10) // 2
        if self.d20() + mod >= self.t["pull_dc"]:
            g.d["harping"] = 0
            self.log(f"   {u.name} pulls G'Norma away from the harp")
        else:
            self.log(f"   {u.name} tries to pull G'Norma away from the harp and fails")
        return True

    def turn(self, u):
        for x in self.units:
            x.d.pop("body_hit_by", None)  # a smite rides only on the hit that just landed
        if self.round == 1 and not getattr(self, "harp_checked", False):
            self.harp_checked = True
            self.harp_start()
        if (
            self.t.get("surprise") == "2014" and self.round == 1 and u.pc
        ):  # a surprised character can't move, act or react
            u.reacted = True
            self.log(f"   {u.name} is surprised")
            return
        if u.pc and self.harp_turn(u): return  # noqa: E701  # pylint: disable=multiple-statements
        if self.round == 2 and u.pc and self.t.get("surprise") == "2014":
            u.reacted = False
        if (
            u.pc and self.t.get("party_targets") == "threat"
        ):  # Joseph, Dec 22: nobody sees hit points over their heads
            base = self.t
            self.t = dict(base, focus=self.threat(u))
            try:
                return super().turn(u)
            finally:
                self.t = base
        if (
            u.name == "the warden" and u.up and u.d.pop("staggered", False)
        ):  # it loses this turn's attack; the double damage ends with it
            u.d["hidden"] = False
            u.d["hurt_by"] = {}
            self.log("   the warden is staggered and doesn't attack")
            return
        if not u.pc and u.d.get("hidden") and u.up:  # False Object ends when it acts
            u.d["hidden"] = False
            self.log(f"   {u.name} was no {'statue' if u.name == 'the warden' else 'bust'}")
        return super().turn(u)

    def threat(self, u):
        """Who u goes after: the warden if u stands next to it, else whatever last attacked u, else
        the nearest foe."""
        foes = self.foes_of(u)
        if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
        w = next((x for x in foes if x.name == "the warden" and self.within(u, x, 1)), None)
        if w: return w.name  # noqa: E701  # pylint: disable=multiple-statements
        last = next((x for x in foes if x.name == u.d.get("attacked_by")), None)
        if last: return last.name  # noqa: E701  # pylint: disable=multiple-statements
        return min(foes, key=lambda x: (self.dist(u, x), x.name)).name

    def attack(self, a, t, w, adv=0, extra=None):
        if t.pc and not a.pc:
            t.d["attacked_by"] = a.name  # what's trying to kill t
        return super().attack(a, t, w, adv, extra)

    def hurt(self, t, n, src, magic=False):
        if (
            t.name == "the warden"
            and t.up
            and not any(w in src for w in t.d.get("immune_words", ()))
        ):
            d = t.d
            a = getattr(self, "acting", None)
            smite = (
                src.endswith("'s smite") and a is not None and d.get("body_hit_by") == a.name
            )  # part of the hit on the body
            if d.get("aiming_body") or smite:
                if d.pop(
                    "aiming_body", False
                ):  # the first hit: it does nothing to it, so they turn to the seals
                    t.ac = d["parts_left"][0]["ac"]
                    d["body_hit_by"] = a.name if a is not None else None
                    self.log(
                        f"   {src} lands on the warden's body and does nothing: the party turns to"
                        " the seals"
                    )
                return self.body(t, n, src)
            if d.get("staggered"):
                n *= 2
                self.log("   (staggered: double damage)")
        super().hurt(t, n, src, magic)
        if (
            t.pc and not t.up and t.d.get("harping")
        ):  # she drops: the song stops (finishing it isn't simulated)
            t.d["harping"] = 0
            self.log(f"   {t.name} drops and the harp falls silent")

    def body(self, t, n, src):
        """Damage to the warden's body: no harm, but 10 in a round staggers it (The Golem,
        Staggering)."""
        d = t.d
        rnd, done = d.get("body", (self.round, 0))
        done = (done if rnd == self.round else 0) + n
        d["body"] = (self.round, done)
        self.log(f"   {src} deals {n} to the warden's body ({done} this round)")
        if self.t.get("stagger") and done >= d["stagger"] and not d.get("staggered"):
            d["staggered"] = True
            d["body"] = (self.round, 0)
            self.staggers = getattr(self, "staggers", 0) + 1
            self.log("   the warden reels: staggered until the end of its next turn")

    def foes_of(
        self, u
    ):  # False Object: the party takes them for busts and a statue until they move
        foes = super().foes_of(u)
        return [x for x in foes if not x.d.get("hidden")] if u.pc else foes


def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {
        **cfg.get("tactics", {}),
        "surprise": cfg["surprise"],
        "caster_first": cfg["caster_first"],
        "party_targets": cfg["party_targets"],
        **{
            k: cfg[k]
            for k in (
                "harp",
                "harp_save_dc",
                "harp_perform_dc",
                "perform_bonus",
                "pull_dc",
                "pull_harper",
                "body_first",
                "stagger",
            )
        },
    }


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    return engine.batch(lambda: units(cfg), t, n, seed, fight=GalleryFight)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    f = GalleryFight(*units(cfg), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=["In the Gallery"] + f.lines)


if __name__ == "__main__":
    a = sys.argv[1:]
    over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a:
        print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else:
        print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))
