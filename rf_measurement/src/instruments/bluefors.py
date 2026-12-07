from blueftc import BlueFTController

class BlueForsFridge(Instrument):
    def __init__(self, name, **kwargs):
        super().__init__(name, **kwargs)
        self._controller = BlueFTController(ip=IP_ADDRESS, 
                                            port=PORT_NUMBER, 
                                            key=API_KEY, 
                                            mixing_chamber_channel_id=MXC_ID,
                                            mixing_chamber_heater_id=MXC_HEATER_ID)
        self.add_parameter("mxc_temperature", unit="K",
            get_cmd=self._controller.get_mxc_temperature)
        self.add_parameter("mxc_setpoint", unit="mK",
            get_cmd=self._controller.get_mxc_heater_setpoint,
            set_cmd= lambda setpoint: self._controller.set_mxc_heater_setpoint(setpoint, use_pid_calib=False)
            )
        self.add_parameter("mxc_mode", 
            get_cmd=self._controller.get_mxc_heater_mode,
            set_cmd=self._controller.set_mxc_heater_mode)