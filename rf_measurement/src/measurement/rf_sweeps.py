import numpy as np
from qcodes.parameters import Parameter, ParameterWithSetpoints
from qcodes.validators import Arrays

class VNATrace:
    def __init__(self,name,center,span,npts,stepsize,averages, averages_on=True):
        self.name = name
        self.center = center
        self.span = span
        self.stepsize = stepsize
        self.ifbw = ifbw
        self.averages = averages
        self.averages_on = averages_on
    
    @property
    def start(self):
        return self.center - self.span/2

    @property
    def stop(self):
        return self.center + self.span/2

    @property
    def num_pts(self):
        return self.span//self.stepsize

class KeysightTrace:
    def __init__(self, name, center, span, npts, pna, trace):
        self.pna = pna
        self.trace = trace
        self.center, self.span, self.npts = center, span, npts

        self.axis = Parameter(
            f"{name}_freq", unit="Hz", label=f"{name} frequency",
            get_cmd=lambda: np.linspace(self.start, self.stop, npts),
            vals=Arrays(shape=(npts,)),
        )
        self.real = ParameterWithSetpoints(
            f"{name}_real", setpoints=(self.axis,),
            get_cmd=lambda: trace.real.get(),
            vals=Arrays(shape=(npts,)),
        )
        self.imag = ParameterWithSetpoints(
            f"{name}_imag", setpoints=(self.axis,),
            get_cmd=lambda: trace.imaginary.get(),
            vals=Arrays(shape=(npts,)),
        )

    @property
    def start(self):
        return self.center - self.span/2

    @property
    def stop(self):
        return self.center + self.span/2

    def acquire(self):
        self.pna.start(self.start)
        self.pna.stop(self.stop)
        self.pna.points(self.npts)
        self.trace.run_sweep()

class AnritsuBand:
    def __init__(self, name, center, span, npts, vna):
        self.vna = vna
        self.center, self.span, self.num_pts = center, span, npts

        self.axis = Parameter(
            f"{name}_freq", unit="Hz", label=f"{name} frequency",
            get_cmd=lambda: np.linspace(self.start, self.stop, npts),
            vals=Arrays(shape=(npts,)),
        )
        self.real = ParameterWithSetpoints(
            f"{name}_real", setpoints=(self.axis,),
            get_cmd=lambda: vna.real,
            vals=Arrays(shape=(npts,)),
        )
        self.imag = ParameterWithSetpoints(
            f"{name}_imag", setpoints=(self.axis,),
            get_cmd=lambda: vna.imag,
            vals=Arrays(shape=(npts,)),
        )

    @property
    def start(self):
        return self.center - self.span/2

    @property
    def stop(self):
        return self.center + self.span/2

    def acquire(self):
        self.vna.start(self.start)
        self.vna.stop(self.stop)
        self.vna.num_pts(self.num_pts)
        self.vna.take_trace()
