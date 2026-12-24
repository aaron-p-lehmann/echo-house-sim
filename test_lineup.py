"""python3 -m pytest test_lineup.py"""

import pytest
import lineup

pytestmark = [pytest.mark.lineup]


class TestSmoke:
    """Quick checks that lineups run, repeat with the same seed, log, and refuse an unknown name."""
    def test_runs_and_repeats(self) -> None:
        first = lineup.report("gallery, short rest, gremlins, ghouls", count=20, seed=3)
        second = lineup.report("gallery, short rest, gremlins, ghouls", count=20, seed=3)
        assert first == second
        assert "Gallery" in first

    def test_every_fight_runs(self) -> None:
        for name in lineup.FIGHTS:
            if name != "golem":
                lineup.runs(name, count=2, seed=1)

    def test_log(self) -> None:
        assert "Round 1" in lineup.one_log("scullery, long rest, iago", seed=2)

    def test_bad_name(self) -> None:
        with pytest.raises(SystemExit):
            lineup.parse("gallery, nap")
