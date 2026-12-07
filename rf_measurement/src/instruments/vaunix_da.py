DEFAULT_DLL = r'C:\Users\eseye\OneDrive\Documents\LDA Win64 SDK 01-17-2025\VNX_atten64.dll'
STEP_DB = 0.05  

class VaunixLDA:

    def __init__(self, 
                 dll_path: str = DEFAULT_DLL, 
                 serial: int | None = None):
        lda = ctypes.WinDLL(dll_path)

        n = lda.fnLDA_GetNumDevices()
        if n <= 0:
            raise RuntimeError("No Vaunix LDA devices found.")

        refs = (c_uint * n)()
        lda.fnLDA_GetDevInfo(refs)
        devices = {lda.fnLDA_GetSerialNumber(refs[i]): refs[i] for i in range(n)}

        if serial is None:
            serial = next(iter(devices))
        elif serial not in devices:
            raise RuntimeError(f"Serial {serial} not found. Available: {list(devices)}.")

        self.serial = serial
        self.ref = devices[serial]
        log.info("Using serial %s, ref %s.", self.serial, self.ref)

        rc = lda.fnLDA_InitDevice(self.ref)
        if rc != 0:
            raise RuntimeError(f"InitDevice failed rc={rc}")
        self.lda = lda

    @property
    def min_db(self) -> float:
        return self.lda.fnLDA_GetMinAttenuationHR(self.ref) * STEP_DB

    @property
    def max_db(self) -> float:
        return self.lda.fnLDA_GetMaxAttenuationHR(self.ref) * STEP_DB

    def set_atten_db(self, db: float) -> None:
        rc = self.lda.fnLDA_SetAttenuationHR(self.ref, int(round(db / STEP_DB)))
        if rc != 0:
            raise RuntimeError(f"SetAttenuationHR failed rc={rc}.")

    def get_atten_db(self) -> float:
        return self.lda.fnLDA_GetAttenuationHR(self.ref) * STEP_DB

class VaunixLDAInstrument(Instrument):
    def __init__(self, name: str, dll_path: str = DEFAULT_DLL,
                 serial: int | None = None, **kwargs):
        super().__init__(name, **kwargs)
        self._da = VaunixLDA(dll_path, serial)
        self.add_parameter(
            "digital_attenuation",
            unit="dB",
            get_cmd=self._da.get_atten_db,
            set_cmd=self._da.set_atten_db,
            vals=Numbers(self._da.min_db, self._da.max_db)
        )

    def get_idn(self):
        return {
            "vendor": None,
            "model": None,
            "serial": None,
            "firmware": None,
        }