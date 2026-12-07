"""
A Device keeps track of how one sample is wired to the rack.

Each gate or DC contact becomes a parameter on the device that points to a
real instrument output (e.g. a Keithley's volt parameter) and adds the
device's own safety limits on top. RF ports are recorded for bookkeeping.

Example:
    dev = Device("WTe2_R1")
    dev.add_gate("bottom_gate", voltage=smu.volt, current=smu.curr,
                 limits=(-7, 7), max_current=500e-12, step=1e-3, inter_delay=0.01)
    dev.add_contact("source", voltage=smu2.volt, current=smu2.curr, limits=(-0.01, 0.01))
    dev.add_contact("drain")                   # grounded, recorded only
    dev.add_rf_port("feedline_in", vna, port=1)
    dev.add_rf_port("feedline_out", vna, port=2, notes="through HEMT")

    station.add_component(dev)                 # wiring is saved with every dataset
    dev.print_wiring()

    dev.bottom_gate(1.5)                       # rejected if outside limits
    dond(LinSweep(dev.bottom_gate, 0, 3, 31), dev.bottom_gate_current, ...)
"""

from qcodes.instrument import Instrument
from qcodes.parameters import DelegateParameter
from qcodes.validators import Numbers


class LeakError(Exception):
    """Raised when the current on a gate or contact exceeds its max_current."""


class CheckedOutput(DelegateParameter):
    """
    A voltage output that checks the current after every set (including every
    ramp step) and raises LeakError if it is above max_current.
    """

    def __init__(self, name, source, current=None, max_current=None, **kwargs):
        super().__init__(name, source, **kwargs)
        self._current = current
        self._max_current = max_current

    def set_raw(self, value):
        self.source(value)
        if self._current is not None and self._max_current is not None:
            i = self._current()
            if abs(i) > self._max_current:
                raise LeakError(f"{self.full_name}: {i:.3e} A at {value:.4f} V")


class Device(Instrument):

    def __init__(self, name, **kwargs):
        super().__init__(name, **kwargs)
        # Human-readable wiring table, saved in the dataset metadata.
        self.metadata["wiring"] = {"gates": {}, "contacts": {}, "rf_ports": {}}
        self._used_outputs = set()

    def add_gate(self, name, voltage, current=None, limits=None,
                 max_current=None, step=None, inter_delay=None):
        """
        Add a gate driven by an instrument voltage output.

        Args:
            name:        e.g. "bottom_gate". Creates dev.<name> (V) and,
                         if current is given, dev.<name>_current (A).
            voltage:     instrument parameter that sets the voltage, e.g. smu.volt
            current:     instrument parameter that reads the current, e.g. smu.curr
            limits:      (min, max) allowed voltage in V
            max_current: leak limit in A, checked after every set
            step:        largest voltage step when ramping (V)
            inter_delay: wait between ramp steps (s)
        """
        self._add_output("gates", name, voltage, current, limits,
                         max_current, step, inter_delay)

    def add_contact(self, name, voltage=None, current=None, limits=None,
                    max_current=None, step=None, inter_delay=None):
        """
        Add a DC contact (e.g. source or drain). Same arguments as add_gate.
        Leave voltage as None for a grounded contact: it is recorded in the
        wiring table but no parameter is created.
        """
        if voltage is None:
            self.metadata["wiring"]["contacts"][name] = {"output": "ground"}
            return
        self._add_output("contacts", name, voltage, current, limits,
                         max_current, step, inter_delay)

    def add_rf_port(self, name, instrument, port=None, notes=""):
        """Record an RF port, e.g. add_rf_port("feedline_in", vna, port=1)."""
        self.metadata["wiring"]["rf_ports"][name] = {
            "instrument": instrument.name,
            "port": port,
            "notes": notes,
        }

    def print_wiring(self):
        for kind, terminals in self.metadata["wiring"].items():
            print(f"{kind}:")
            for name, info in terminals.items():
                print(f"  {name}: {info}")

    def _add_output(self, kind, name, voltage, current, limits,
                    max_current, step, inter_delay):
        # Don't let two gates/contacts drive the same instrument output.
        if voltage.full_name in self._used_outputs:
            raise ValueError(f"{voltage.full_name} is already assigned on {self.name}")
        self._used_outputs.add(voltage.full_name)

        self.add_parameter(
            name,
            parameter_class=CheckedOutput,
            source=voltage,
            current=current,
            max_current=max_current,
            unit="V",
            vals=Numbers(*limits) if limits is not None else None,
            step=step,
            inter_delay=inter_delay if inter_delay is not None else 0,
        )
        if current is not None:
            self.add_parameter(f"{name}_current", parameter_class=DelegateParameter,
                               source=current, unit="A")

        self.metadata["wiring"][kind][name] = {
            "output": voltage.full_name,
            "current": current.full_name if current is not None else None,
            "limits_V": limits,
            "max_current_A": max_current,
        }
