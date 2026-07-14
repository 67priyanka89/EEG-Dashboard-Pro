# eeg/lsl_receiver.py

import threading
import numpy as np

try:
    from pylsl import StreamInlet, resolve_byprop
    LSL_AVAILABLE = True
except ImportError:
    LSL_AVAILABLE = False

# Mitsar 19-channel standard mapping (from Harshal's code)
MITSAR_19_CHANNELS = [
    "Fp1", "Fp2", "F7", "F3", "Fz", "F4", "F8",
    "T3", "C3", "Cz", "C4", "T4",
    "T5", "P3", "Pz", "P4", "T6",
    "O1", "O2"
]


class LSLReceiver:
    def __init__(self):
        self.inlet = None
        self.running = False
        self.thread = None
        self.callback = None
        self.n_channels = 0
        self.sample_rate = 250
        self.device_name = ""
        self.channel_names = []

    def find_stream(self, stream_type="EEG", timeout=5):
        if not LSL_AVAILABLE:
            return False, "pylsl not installed. Run: pip install pylsl"

        print("Looking for EEG LSL stream...")
        streams = resolve_byprop("type", stream_type, timeout=timeout)

        if not streams:
            return False, "No LSL stream found. Check device is on and streaming."

        self.inlet = StreamInlet(streams[0])
        info = self.inlet.info()
        self.n_channels = info.channel_count()
        self.sample_rate = int(info.nominal_srate()) or 250
        self.device_name = info.name()

        # Device-specific sample rate correction
        if self.sample_rate == 0:
            if "mitsar" in self.device_name.lower():
                self.sample_rate = 500
            elif "brain" in self.device_name.lower():
                self.sample_rate = 1000
            else:
                self.sample_rate = 250

        # Channel names: use Mitsar mapping if 19ch Mitsar device
        if self.n_channels == 19 and "mitsar" in self.device_name.lower():
            self.channel_names = MITSAR_19_CHANNELS
        else:
            self.channel_names = [f"Ch{i+1}" for i in range(self.n_channels)]

        msg = (
            f"Connected: {self.device_name} | "
            f"{self.n_channels} channels | "
            f"{self.sample_rate} Hz"
        )
        print(msg)
        return True, msg

    def start_stream(self, callback):
        """callback receives numpy array of shape (n_channels,) per sample."""
        if not self.inlet:
            raise RuntimeError("No stream connected. Call find_stream() first.")

        self.callback = callback
        self.running = True
        self.thread = threading.Thread(target=self._pull_loop, daemon=True)
        self.thread.start()

    def _pull_loop(self):
        """Uses pull_chunk (like Harshal's code) for smoother real-time data."""
        buffer_size = self.sample_rate * 2  # 2 second buffer
        data_buffer = np.zeros((buffer_size, self.n_channels))

        while self.running:
            samples, timestamps = self.inlet.pull_chunk()
            if samples:
                samples = np.array(samples)
                n_new = len(samples)

                # Roll buffer and insert new samples (same as Harshal's approach)
                data_buffer = np.roll(data_buffer, -n_new, axis=0)
                data_buffer[-n_new:, :] = samples

                # Send each new sample to callback
                for i in range(n_new):
                    if self.callback:
                        self.callback(data_buffer[-n_new + i, :])

    def stop_stream(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=1)