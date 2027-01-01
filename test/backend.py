"""main.py with a made-up device: python3 test/backend.py (npm test runs it too)."""
import asyncio
import json
import os
import sys
import tempfile
import time
import types
import unittest

root = tempfile.mkdtemp()
import logging
sys.modules["decky"] = types.SimpleNamespace(DECKY_PLUGIN_SETTINGS_DIR=os.path.join(root, "settings"), DECKY_PLUGIN_RUNTIME_DIR=os.path.join(root, "runtime"), DECKY_USER_HOME=root, logger=logging.getLogger("t"))
logging.disable(logging.CRITICAL)
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import main

DECK = {"type": "Battery", "present": 1, "status": "Discharging", "current_now": 2000000, "voltage_now": 8000000, "voltage_min_design": 7700000,
        "charge_full": 4675000, "charge_full_design": 5195000, "cycle_count": 112}
CHARGER = {"type": "Mains", "online": 0}
PAD = {"type": "Battery", "scope": "Device", "status": "Discharging", "power_now": 90000000}


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        main.SUPPLIES = os.path.join(self.dir, "supplies")
        main.BLOCKS = os.path.join(self.dir, "block")
        main.SCREENS = os.path.join(self.dir, "drm")
        main.MOUNTS = os.path.join(self.dir, "mounts")
        main.recorder = main.Recorder()
        if os.path.exists(main.recorder.file()):
            os.remove(main.recorder.file())

    def write(self, path, text):
        path = os.path.join(self.dir, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(f"{text}\n")

    def device(self, **supplies):
        for name, values in supplies.items():
            for k, v in values.items():
                self.write(f"supplies/{name}/{k}", v)

    def test_screen_in_use(self):
        def told(**screens):
            for name, state in screens.items():
                status, enabled = state.split()
                self.write(f"drm/card1-{name.replace('_', '-')}/status", status)
                self.write(f"drm/card1-{name.replace('_', '-')}/enabled", enabled)
            return asyncio.run(main.Plugin().screen())
        self.assertEqual(told(), {"external": None, "report": "none"})
        self.write("drm/version", "drm 1.1.0")
        self.write("drm/card1/dev", "226:1")
        self.assertIs(told(DP_1="disconnected disabled")["external"], None)
        self.assertEqual(told(eDP_1="connected enabled"), {"external": False, "report": "eDP-1 on"})
        self.assertEqual(told(eDP_1="connected disabled", DP_1="connected enabled"), {"external": True, "report": "DP-1 on, eDP-1 off"})
        self.assertIs(told(eDP_1="connected enabled")["external"], True)  # both on: Steam's picture goes to the external one
        self.assertIs(told(DP_1="connected disabled")["external"], False)  # plugged in, but not used
        self.assertIs(told(eDP_1="connected disabled")["external"], None)  # all off: asleep
        self.assertIs(told(DP_1="disconnected disabled")["external"], False)

    def test_figures(self):
        self.device(BAT1=DECK, ACAD=CHARGER, pad=PAD)
        self.assertAlmostEqual(main.drawn(), 16)
        b = main.battery()
        self.assertAlmostEqual(b["full"], 36, 1)
        self.assertAlmostEqual(b["design"], 40, 1)
        self.assertAlmostEqual(b["health"], 0.9, 2)
        self.assertEqual(b["cycles"], 112)

    def test_watts_told_outright(self):
        self.device(BAT0={"type": "Battery", "status": "Discharging", "power_now": -24000000, "energy_full": 75000000, "energy_full_design": 80000000})
        self.assertAlmostEqual(main.drawn(), 24)
        self.assertEqual(main.battery(), {"full": 75, "design": 80, "health": 0.9375, "cycles": None})

    def test_only_on_battery(self):
        self.device(BAT1=DECK, ACAD={"type": "Mains", "online": 1})
        self.assertIsNone(main.drawn())
        self.device(BAT1={"status": "Charging"}, ACAD={"online": 0})
        self.assertIsNone(main.drawn())

    def test_nothing_made_up(self):
        self.assertIsNone(main.battery())
        self.assertIsNone(main.drawn())
        self.device(BAT1={"type": "Battery", "status": "Discharging", "cycle_count": 0, "charge_full": 9, "charge_full_design": 10, "current_now": 0, "voltage_now": 8000000})
        self.assertEqual(main.battery(), {"full": None, "design": None, "health": 0.9, "cycles": None})
        self.assertIsNone(main.drawn())

    def test_sd_card(self):
        os.makedirs(os.path.join(self.dir, "my card"))
        self.write("mounts", f"/dev/mmcblk0p8 /home ext4 rw 0 0\n/dev/sda1 {self.dir} ext4 rw 0 0")
        self.write("block/mmcblk0/device/type", "MMC")
        self.assertIsNone(main.sd_card())
        self.write("mounts", f"/dev/mmcblk0p8 /home ext4 rw 0 0\n/dev/mmcblk1p1 {self.dir}/my\\040card ext4 rw 0 0")
        self.write("block/mmcblk1/device/type", "SD")
        self.assertGreater(main.sd_card()["total"], 0)

    def record(self, steps, saves=10):
        """steps: seconds awake and asleep between the readings."""
        self.device(BAT1=DECK, ACAD=CHARGER)
        now = [0.0, 0.0]
        left = list(steps)
        sleep, clocks, every = asyncio.sleep, main.clocks, main.SAVE_AFTER

        async def pass_(_):
            if not left:
                await sleep(3600)
            awake, asleep = left.pop(0)
            now[0] += awake
            now[1] += awake + asleep
            await sleep(0)

        async def go():
            plugin = main.Plugin()
            await plugin.playing(7)
            await plugin.playing(7)  # told twice
            while left:
                await sleep(0)
            await sleep(0.01)
            await plugin.playing(0)
        main.clocks, main.SAVE_AFTER = (lambda: tuple(now)), saves
        main.asyncio = types.SimpleNamespace(**{k: getattr(asyncio, k) for k in ("create_task", "gather")}, sleep=pass_)
        try:
            asyncio.run(go())
        finally:
            main.clocks, main.SAVE_AFTER, main.asyncio = clocks, every, asyncio

    def test_recorded_without_sleep_and_kept(self):
        self.record([(30, 0)] * 59)
        self.assertEqual(main.recorder.heaviest(), [])  # not half an hour yet
        self.record([(30, 0), (30, 7200), (30, 0)])
        main.recorder = main.Recorder()  # a restart
        self.assertEqual(sum(g["7"][0] for g in main.recorder.all().values()), 61 * 30)
        self.assertEqual([(g["appid"], round(g["watts"])) for g in main.recorder.heaviest()], [(7, 16)])

    def test_last_30_days_heaviest_first(self):
        day = lambda back: time.strftime("%Y-%m-%d", time.localtime(time.time() - back * 86400))
        os.makedirs(os.path.dirname(main.recorder.file()), exist_ok=True)
        with open(main.recorder.file(), "w") as f:
            json.dump({"days": {day(40): {"1": [9000, 900000]}, day(3): {"1": [1800, 18000], "2": [900, 18000]}, day(0): {"2": [900, 18000], "3": [60, 6000]}}}, f)
        self.assertEqual(main.recorder.heaviest(), [{"appid": 2, "watts": 20}, {"appid": 1, "watts": 10}])

    def test_damaged_history(self):
        os.makedirs(os.path.dirname(main.recorder.file()), exist_ok=True)
        with open(main.recorder.file(), "w") as f:
            f.write('{"days": {"2026')
        told = asyncio.run(main.Plugin().device())
        self.assertEqual((told["games"], told["battery"], told["sd"]), ([], None, None))
        self.assertGreater(told["internal"]["free"], 0)
        json.dumps(told)

    def gamescope(self, *names, fails=""):
        """Sockets, and a gamescopectl that writes down what it's told. It fails on the one named in `fails`."""
        main.RUNTIME = os.path.join(self.dir, "run")
        main.colours = main.Colours()
        main.LOOK_AGAIN = 0.05
        folder = f"run/{os.getuid()}"
        for n in names:
            self.write(f"{folder}/{n}", "")
        self.write("bin/gamescopectl", f"""#!/bin/sh
[ -n "$LD_LIBRARY_PATH" ] && exit 9
[ "$XDG_RUNTIME_DIR" = "{self.dir}/{folder}" ] || exit 8
[ "$GAMESCOPE_WAYLAND_DISPLAY" = "{fails}" ] && echo "no such one" && exit 1
echo "$GAMESCOPE_WAYLAND_DISPLAY $1" >> {self.dir}/told""")
        os.chmod(os.path.join(self.dir, "bin/gamescopectl"), 0o755)
        was = {k: os.environ.get(k) for k in ("PATH", "LD_LIBRARY_PATH")}
        os.environ.update(PATH=os.path.join(self.dir, "bin") + ":" + os.environ["PATH"], LD_LIBRARY_PATH="/decky")
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v) for k, v in was.items()])
        return os.path.join(self.dir, folder)

    def told(self):
        path = os.path.join(self.dir, "told")
        if not os.path.exists(path):
            return []
        with open(path) as f:
            return f.read().splitlines()

    def test_colour_table(self):
        def rows(s, c):
            lines = main.table(s, c).splitlines()
            self.assertEqual(lines[0], f"LUT_3D_SIZE {main.GRID}")
            self.assertEqual(len(lines), 1 + main.GRID ** 3)
            return [tuple(map(float, line.split())) for line in lines[1:]]
        last, middle = main.GRID - 1, main.GRID // 2

        def at(r, g, b):
            return r + main.GRID * (g + main.GRID * b)

        def gap(c):
            return max(c) - min(c)
        same, rich, plain, strong = rows(100, 100), rows(200, 100), rows(50, 100), rows(100, 120)
        self.assertEqual([same[0], same[last], same[-1]], [(0, 0, 0), (1, 0, 0), (1, 1, 1)])  # red first
        for t in (rich, plain, strong):  # greys stay grey
            self.assertEqual([t[0], t[at(middle, middle, middle)], t[-1]], [(0, 0, 0), (0.5, 0.5, 0.5), (1, 1, 1)])
        spot = at(middle + 4, middle, middle - 4)
        self.assertAlmostEqual(gap(rich[spot]), 2 * gap(same[spot]), 4)
        self.assertAlmostEqual(gap(plain[spot]), gap(same[spot]) / 2, 4)
        self.assertLess(strong[at(8, 8, 8)][0], same[at(8, 8, 8)][0])

    def test_colours_untouched_while_off(self):
        self.gamescope("gamescope-0")

        async def run():
            plugin = main.Plugin()
            await plugin._main()
            self.assertTrue((await plugin.colours(False, 150, 100))["ok"])
            self.assertTrue((await plugin.colours(True, 100, 100))["ok"])
            await plugin._unload()
        asyncio.run(run())
        self.assertEqual(self.told(), [])

    def test_colours_given_again_and_taken_back(self):
        folder = self.gamescope("gamescope-0", "gamescope-0.lock", "gamescope-1")

        async def run():
            plugin = main.Plugin()
            self.assertTrue((await plugin.colours(True, 150, 110))["ok"])
            await asyncio.sleep(0.3)
            self.assertEqual(self.told(), ["gamescope-0 set_look"])  # once, and not the game's own
            os.rename(os.path.join(folder, "gamescope-0"), os.path.join(folder, "old"))
            self.write(f"run/{os.getuid()}/gamescope-0", "")  # started again
            await asyncio.sleep(0.3)
            self.assertEqual(self.told(), ["gamescope-0 set_look"] * 2)
            await plugin.colours(True, 100, 100)
            self.assertEqual(self.told()[2:], ["gamescope-0 unset_look"])
            await plugin.colours(True, 120, 100)
            await plugin._unload()
            self.assertEqual(self.told()[3:], ["gamescope-0 set_look", "gamescope-0 unset_look"])
            self.assertFalse(os.path.exists(main.colours.file()))
            self.assertIsNone(main.colours.task)
        asyncio.run(run())

    def test_colours_after_sleep(self):
        self.gamescope("gamescope-0")
        real, slept = main.clocks, [0]
        main.clocks = lambda: (real()[0], real()[1] + slept[0])
        self.addCleanup(setattr, main, "clocks", real)

        async def run():
            await main.colours.set(True, 150, 100)
            await asyncio.sleep(0.1)
            slept[0] = 60
            await asyncio.sleep(0.3)
            await main.colours.stop()
        asyncio.run(run())
        self.assertEqual(self.told(), ["gamescope-0 set_look"] * 2)

    def test_colours_after_a_crash(self):
        self.gamescope("gamescope-0")

        async def run():
            await main.colours.set(True, 150, 100)
            await main.colours.stop()
            main.colours = main.Colours()
            await main.Plugin()._main()
        asyncio.run(run())
        self.assertEqual(self.told(), ["gamescope-0 set_look", "gamescope-0 unset_look"])

    def test_colours_not_taken(self):
        self.gamescope("gamescope-0", fails="gamescope-0")

        async def run():
            plugin = main.Plugin()
            r = await plugin.colours(True, 150, 100)
            self.assertFalse(r["ok"])
            self.assertIn("no such one", r["report"])
            self.write(f"run/{os.getuid()}/gamescope-1", "")  # one that doesn't answer is passed over
            await asyncio.sleep(0.3)
            self.assertEqual(self.told(), ["gamescope-1 set_look"])
            await plugin._unload()
        asyncio.run(run())


unittest.main(verbosity=0)
