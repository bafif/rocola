from __future__ import annotations

import pytest

from rocola.effects import EffectsGovernor, parse_level


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("completo", "completo"),
        (" Suave ", "suave"),
        ("off", "apagado"),
        ("full", "completo"),
        ("soft", "suave"),
        ("turbo", "suave"),
        (3, "suave"),
        (None, "suave"),
    ],
)
def test_parse_level(value, expected):
    assert parse_level(value, "suave") == expected


def run(governor: EffectsGovernor, ms: float, frames: int) -> list[bool]:
    return [governor.frame(ms) for _ in range(frames)]


def test_fast_frames_keep_the_level():
    gov = EffectsGovernor("completo")
    assert not any(run(gov, 12.0, gov.WINDOW * 5))
    assert gov.level == "completo"


def test_slow_frames_slow_the_animations_and_never_stop_them(capsys):
    gov = EffectsGovernor("completo")
    changed = run(gov, 45.0, gov.WINDOW)
    assert changed[-1] and not any(changed[:-1])
    assert gov.level == "suave"
    run(gov, 200.0, gov.WINDOW * 20)
    assert gov.level == "suave"  # only the setting turns them off
    assert "completo -> suave" in capsys.readouterr().err


def test_a_few_slow_frames_do_not_lower_it():
    gov = EffectsGovernor("completo")
    run(gov, 900.0, gov.WINDOW // 3)
    run(gov, 12.0, gov.WINDOW - gov.WINDOW // 3)
    assert gov.level == "completo"


def test_it_goes_back_up_when_there_is_time_to_spare():
    gov = EffectsGovernor("completo")
    run(gov, 45.0, gov.WINDOW)
    run(gov, 5.0, gov.WINDOW * (gov.CALM - 1))
    assert gov.level == "suave"
    run(gov, 5.0, gov.WINDOW)
    assert gov.level == "completo"


def test_it_never_goes_above_what_was_chosen():
    gov = EffectsGovernor("suave")
    run(gov, 1.0, gov.WINDOW * gov.CALM * 2)
    assert gov.level == "suave"
