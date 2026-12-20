"""Source observation plots keep keyboard travel bounded and labels inspectable."""

from pathlib import Path

from bijux_pollenomics.reporting.map_document import template

from ..support import run_node_json


def test_plot_navigation_moves_within_one_plot_and_restores_focus() -> None:
    source = (Path(template.__file__).parent / "assets/pollen-diagram.js").read_text()
    result = run_node_json(
        source
        + """
class FakeElement {
  constructor(plot = null) { this.plot = plot; }
  closest(selector) {
    if (selector === '.source-diagram-plot') return this.plot || this;
    return this.plot ? this : null;
  }
  focus() { focused = this; }
}
globalThis.Element = FakeElement;
let focused = null;
const plot = new FakeElement();
const marks = Array.from({length: 449}, () => new FakeElement(plot));
plot.querySelectorAll = () => marks;
const states = [];
function press(target, key) {
  let prevented = false;
  navigateSourceObservations({target, key, preventDefault(){prevented = true;}});
  states.push([focused === plot ? 'plot' : marks.indexOf(focused), prevented]);
}
press(plot, 'ArrowRight');
press(marks[0], 'ArrowDown');
press(marks[1], 'End');
press(marks[448], 'Home');
press(marks[0], 'Escape');
press(plot, 'Tab');
const empty = new FakeElement();
empty.querySelectorAll = () => [];
press(empty, 'ArrowRight');
console.log(JSON.stringify(states));
"""
    )
    assert result == [
        [0, True],
        [1, True],
        [448, True],
        [0, True],
        ["plot", True],
        ["plot", False],
        ["plot", False],
    ]
