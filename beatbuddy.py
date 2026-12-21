"""Explicit BeatBuddy MIDI control, with wired and BLE MIDI transports."""

import asyncio
import re
import threading
import time

MIDI_SERVICE = "03b80e5a-ede8-4b33-a751-6ce34ec4c700"
MIDI_CHARACTERISTIC = "7772e5db-3868-4112-a1a9-f2669d106bf3"
MAPPING = re.compile(r"(?im)^\s*\{\s*meta\s*:\s*rpcs_beatbuddy\s+(\d+)\s*/\s*(\d+)\s*\}\s*$")


def song_mapping(text):
    match = MAPPING.search(text or "")
    if not match:
        return None
    folder, song = map(int, match.groups())
    return (folder, song) if 1 <= folder <= 16384 and 1 <= song <= 128 else None


def commands(action, channel, mapping=None, part=127):
    if type(channel) is not int or not 1 <= channel <= 16:
        raise ValueError("Choose a MIDI channel from 1 to 16.")
    cc, pc = 0xB0 + channel - 1, 0xC0 + channel - 1
    if action == "select":
        if not mapping:
            raise ValueError("Set the BeatBuddy song in Performance cues first.")
        folder, song = mapping
        folder -= 1
        return [[cc, 0, folder // 128], [cc, 32, folder % 128], [pc, song - 1]]
    if action == "transition":
        if type(part) is not int or not (1 <= part <= 32 or part == 127):
            raise ValueError("Choose a valid BeatBuddy song part.")
        return [[cc, 113, part], [cc, 113, 0]]
    controller = {"start": 114, "stop": 115, "fill": 112}
    if action in controller:
        return [[cc, controller[action], 1]]
    if action == "test":
        # A harmless MIDI Active Sensing byte tests the transport without starting drums.
        return [[0xFE]]
    raise ValueError("Unknown BeatBuddy command.")


def ble_packet(message, milliseconds=None):
    timestamp = int(time.monotonic() * 1000 if milliseconds is None else milliseconds) & 8191
    return bytes([0x80 | (timestamp >> 7), 0x80 | (timestamp & 127), *message])


def ble_messages(packet):
    # Each event starts with its low timestamp. Channel messages may reuse running status.
    data = list(packet)
    if len(data) < 3 or not data[0] & 0x80:
        return
    index = 1
    running = None
    while index < len(data):
        if not data[index] & 0x80:
            return
        index += 1
        if index >= len(data):
            return
        if data[index] & 0x80:
            status = data[index]
            index += 1
            if status < 0xF0:
                running = status
        elif running is not None:
            status = running
        else:
            return
        length = 0 if status >= 0xF8 else 1 if status & 0xF0 in (0xC0, 0xD0) else 2 if status < 0xF0 else None
        if length is None or index + length > len(data) or any(value & 0x80 for value in data[index:index + length]):
            return
        yield [status, *data[index:index + length]]
        index += length


class Wired:
    def __init__(self, output, input_name, feedback):
        import rtmidi
        self.out = rtmidi.MidiOut()
        self.output_name = output
        self.input = None
        try:
            self.out.open_port(self.out.get_ports().index(output))
            if input_name:
                self.input = rtmidi.MidiIn()
                self.input.open_port(self.input.get_ports().index(input_name))
                self.input.ignore_types(sysex=True, timing=False, sensing=True)
                self.input.set_callback(lambda event, _: feedback(event[0]))
        except Exception:
            self.close()
            raise

    def connected(self):
        return self.out.is_port_open() and self.output_name in self.out.get_ports()

    def send(self, message):
        self.out.send_message(message)

    def close(self):
        if self.input:
            self.input.cancel_callback()
            self.input.close_port()
        self.out.close_port()


class Bluetooth:
    def __init__(self, address, feedback):
        import bleak
        self.loop = asyncio.new_event_loop()
        self.client = None
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        async def connect():
            self.client = bleak.BleakClient(address, timeout=12)
            await self.client.connect()
            if self.client.services.get_characteristic(MIDI_CHARACTERISTIC) is None:
                raise ValueError("The selected device does not offer BLE MIDI.")
            def receive(_, packet):
                for message in ble_messages(packet):
                    feedback(message)
            await self.client.start_notify(MIDI_CHARACTERISTIC, receive)
        try:
            self.run(connect(), 18)
        except Exception:
            self.close()
            raise

    def run(self, coroutine, timeout=5):
        future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        try:
            return future.result(timeout)
        except Exception:
            future.cancel()
            raise

    def connected(self):
        return bool(self.client and self.client.is_connected)

    def send(self, message):
        self.run(self.client.write_gatt_char(MIDI_CHARACTERISTIC, ble_packet(message), response=False))

    def close(self):
        try:
            if self.connected():
                self.run(self.client.disconnect())
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(timeout=3)
            if not self.thread.is_alive():
                self.loop.close()


def discover(kind):
    if kind == "wired":
        import rtmidi
        return {"outputs": [{"id": name, "name": name} for name in rtmidi.MidiOut().get_ports()],
                "inputs": [{"id": name, "name": name} for name in rtmidi.MidiIn().get_ports()]}
    if kind == "bluetooth":
        from bleak import BleakScanner
        async def scan():
            return await BleakScanner.discover(timeout=5, service_uuids=[MIDI_SERVICE])
        return {"outputs": [{"id": device.address, "name": device.name or device.address} for device in asyncio.run(scan())], "inputs": []}
    raise ValueError("Choose a MIDI connection type.")


class Controller:
    def __init__(self):
        self.lock = threading.RLock()
        self.feedback_lock = threading.Lock()
        self.transport = None
        self.config = {"kind": "wired", "output": "", "input": "", "channel": 1, "model": "original", "auto": False}
        self.last = None
        self.feedback = None
        self.last_seen = None
        self.error = ""
        self.bank = [None, None]
        self.playing = None

    def receive(self, message):
        with self.feedback_lock:
            if not message:
                return
            status = message[0]
            channel = self.config["channel"] - 1
            label = None
            confirmed = None
            if status == 0xFA:
                label, confirmed, self.playing = "Playback started", "start", True
            elif status == 0xFC:
                label, confirmed, self.playing = "Playback stopped", "stop", False
            elif status == 0xB0 + channel and len(message) == 3:
                if message[1] in (0, 32):
                    self.bank[message[1] // 32] = message[2]
                elif message[1] == 102:
                    label, confirmed = "Song part changed", "transition"
            elif status == 0xC0 + channel and len(message) == 2:
                label = "Song selection feedback"
                if self.last and self.last["action"] == "select" and self.last["messages"][-1] == message and self.bank == [row[2] for row in self.last["messages"][:2]]:
                    confirmed = "select"
            if label:
                self.feedback = {"message": label, "time": time.time()}
                if self.last and self.last["action"] == confirmed:
                    self.last["confirmed"] = True

    def disconnect(self):
        with self.lock:
            if self.transport:
                try:
                    self.transport.close()
                except Exception:
                    pass
                self.transport = None
            self.playing = None
            self.error = ""

    def connect(self, values, current_song):
        with self.lock:
            kind = values.get("kind")
            channel = values.get("channel")
            output = values.get("output")
            if kind not in ("wired", "bluetooth") or not isinstance(output, str) or not output or len(output) > 250:
                raise ValueError("Choose a MIDI output.")
            commands("test", channel)
            model = values.get("model", "original")
            if model not in ("original", "2"):
                raise ValueError("Choose a BeatBuddy model.")
            config = {"kind": kind, "output": output, "input": str(values.get("input", ""))[:250], "channel": channel,
                      "model": model, "auto": values.get("auto") is True}
            self.disconnect()
            if any(config[key] != self.config[key] for key in ("kind", "output", "channel", "model")):
                self.last = None
            self.config = config
            self.last_seen = current_song
            self.feedback = None
            self.bank = [None, None]
            self.error = ""
            try:
                self.transport = Wired(output, config["input"], self.receive) if kind == "wired" else Bluetooth(output, self.receive)
            except Exception as exc:
                self.error = "Could not open the MIDI interface. Check pairing or cabling."
                raise ValueError(self.error) from exc

    def status(self):
        with self.lock, self.feedback_lock:
            connected = bool(self.transport and self.transport.connected())
            if self.transport and not connected:
                self.error = "MIDI disconnected. Reconnect before sending commands."
            return {"connected": connected, "config": dict(self.config),
                    "last": dict(self.last) if self.last else None, "feedback": self.feedback, "error": self.error,
                    "playing": self.playing}

    def send(self, action, mapping=None, part=127):
        with self.lock:
            if action == "retry":
                if not self.last:
                    raise ValueError("There is no BeatBuddy command to retry.")
                action, messages = self.last["action"], self.last["messages"]
            else:
                messages = commands(action, self.config["channel"], mapping, part)
            with self.feedback_lock:
                self.last = {"action": action, "messages": messages, "sent": False, "confirmed": False, "time": time.time()}
            if not self.transport or not self.transport.connected():
                self.error = "Connect the MIDI interface before sending commands."
                raise ValueError(self.error)
            try:
                for message in messages:
                    self.transport.send(message)
                self.last["sent"] = True
                self.error = ""
                if action == "start":
                    self.playing = True
            except Exception as exc:
                self.disconnect()
                self.error = "MIDI disconnected. Reconnect before sending commands."
                raise ValueError(self.error) from exc

    def sync(self, current_song, mapping):
        with self.lock:
            changed = current_song != self.last_seen
            self.last_seen = current_song
            if changed and current_song and mapping and self.config["auto"] and self.transport and self.transport.connected() and not self.playing:
                self.send("select", mapping)


controller = Controller()
