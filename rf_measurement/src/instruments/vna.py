import time
from abc import abstractmethod

import numpy as np
import pyvisa
from qcodes.instrument import Instrument
from qcodes.instrument_drivers.Keysight import KeysightP9374A


class VNA(Instrument):
    """
    Parent class for all VNAs.

    Settings (power, IF bandwidth, averaging) live on the VNA. The frequency
    band lives on a VNATrace (see trace.py), so one VNA can measure several
    resonators in a row.

    Every VNA subclass must provide:
        take_trace(trace):  sweep the trace's band, fill trace._real and trace._imag
        averages_on():      turn on trace averaging

    If a subclass is missing any of these, creating it raises an error.
    """

    @abstractmethod
    def take_trace(self, trace):
        """Sweep the trace's frequency band and store S21 in trace._real and trace._imag."""

    @abstractmethod
    def averages_on(self):
        """Turn on trace averaging."""

    def measure(self, *traces):
        """
        Return the list of things to pass to dond to take and save each trace.

        Example:
            traces = [VNATrace("lambda2", 2.965e9, 50e6, 100e3),
                      VNATrace("sample",  3.288e9, 50e6, 100e3)]
            dond(gate_sweep, smu.curr, *vna.measure(*traces), measurement_name="...")
        """
        params = []
        for t in traces:
            # t=t makes each lambda keep its own trace (otherwise all would use the last one).
            params += [lambda t=t: self.take_trace(t), t.real, t.imag]
        return params


class AnritsuVNA(VNA):

    def __init__(self,
                 name,
                 address='USB::2907::65488::1626751::INSTR',
                 **kwargs):

        super().__init__(name, **kwargs)
        self._vna = pyvisa.ResourceManager().open_resource(address)

        self.add_parameter("start",
                           unit="Hz",
                           get_cmd=lambda: self._vna.query("SENS1:FREQ:STAR?"),
                           set_cmd=lambda start: self._vna.write(f"SENS1:FREQ:STAR {start}"),
                           get_parser=float,
                           )
        self.add_parameter("stop",
                           unit="Hz",
                           get_cmd=lambda: self._vna.query("SENS1:FREQ:STOP?"),
                           set_cmd=lambda stop: self._vna.write(f"SENS1:FREQ:STOP {stop}"),
                           get_parser=float
                           )
        self.add_parameter("num_pts",
                           get_cmd=lambda: self._vna.query("SENS1:SWE:POIN?"),
                           set_cmd=lambda num_pts: self._vna.write(f"SENS1:SWE:POIN {num_pts}"),
                           get_parser=lambda i: int(float(i))
                           )
        self.add_parameter("ifbw",
                           unit="Hz",
                           get_cmd=lambda: self._vna.query("SENS1:BAND:RES?"),
                           set_cmd=lambda ifbw: self._vna.write(f"SENS1:BAND:RES {ifbw}"),
                           get_parser=lambda i: int(float(i))
                           )
        self.add_parameter("num_avgs",
                           get_cmd=lambda: self._vna.query("SENS1:AVER:COUN?"),
                           set_cmd=lambda num_avgs: self._vna.write(f"SENS1:AVER:COUN {num_avgs}"),
                           get_parser=lambda i: int(float(i))
                           )
        self.add_parameter("power",
                           unit="dBm",
                           get_cmd=lambda: self._vna.query("SOUR1:POW:PORT1:LEV:IMM:AMP?"),
                           set_cmd=lambda power: self._vna.write(f"SOUR1:POW:PORT1:LEV:IMM:AMP {power}"),
                           get_parser=float
                           )

    def averages_on(self):
        self._vna.write("SENS1:AVER:STAT ON")

    def take_trace(self, trace, timeout=10000):
        """timeout is in ms (pyvisa's unit)."""

        # Set the VNA to the trace's frequency band.
        self.start(trace.start)
        self.stop(trace.stop)
        self.num_pts(trace.num_pts)

        # Now trigger trace.
        self._vna.timeout = timeout
        self._vna.write("TRIG:SOUR REM")
        time.sleep(0.1)
        self._vna.write("SENS1:HOLD:FUNC SING")
        time.sleep(0.1)
        self._vna.write("SENS1:AVER:CLE")
        time.sleep(0.1)
        self._vna.write("TRIG:SEQ:REM:SING")
        self._vna.query("*OPC?")

        # Read the S21 data: one "re,im" pair per line.
        raw_data = self._vna.query("CALC1:DATA:SDAT?")
        data = raw_data.strip().split('\n')
        output = np.zeros((len(data), 2))
        for line in range(len(data)):
            if line == 0:
                points = data[line][11:].split(',')
            else:
                points = data[line].strip('#').split(',')
            re = float(points[0])
            im = float(points[1])
            output[line, :] = [re, im]

        # Store the data in the trace object.
        trace._real = output[:, 0]
        trace._imag = output[:, 1]


class KeysightVNA(KeysightP9374A, VNA):

    def __init__(self, name, address, **kwargs):
        super().__init__(name, address, **kwargs)

        # Safety: only drive port 1 -> port 2 (S21), so we never drive the
        # HEMT output. Keep the output off until this is checked.
        self.output(0)
        self._trace = self.enable_trace(1)
        self._trace.trace("S21")
        if len(self.traces) != 1:
            raise RuntimeError(
                "More than one VNA trace is active. Disable the others before measuring."
            )
        self.output(1)

    def averages_on(self):
        self.averages_enabled(True)

    def take_trace(self, trace):
        # Set the VNA to the trace's frequency band.
        self.start(trace.start)
        self.stop(trace.stop)
        self.points(trace.num_pts)

        # Run the sweep (repeats it if averaging is on) and store the data.
        self._trace.run_sweep()
        trace._real = self._trace.real()
        trace._imag = self._trace.imaginary()
