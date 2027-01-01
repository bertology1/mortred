"""The part of Game Atlas that reads the device: what the battery gives while a game runs, its health, free space, and
which screen is in use. And the one that changes something: the screen's colours, while the player has that on.

It needs no root, and sends nothing anywhere. While no game runs it only answers when asked; while one does, it takes one
reading every 30 seconds, on battery only. While the colours are changed, it looks every 5 seconds whether they have to be set again.
"""
import asyncio
import json
import os
import re
import shutil
import time

import decky

SUPPLIES = "/sys/class/power_supply"
BLOCKS = "/sys/block"
SCREENS = "/sys/class/drm"
OWN = ("eDP", "LVDS", "DSI")  # how a built-in screen is connected
MOUNTS = "/proc/mounts"
EVERY = 30  # seconds
SAVE_AFTER = 10  # readings
KEEP_DAYS = 30
ENOUGH = 30 * 60  # seconds, before a game is listed
RUNTIME = "/run/user"
LOOK_AGAIN = 5  # seconds
GRID = 33  # colours a side in the table gamescope gets
LUMA = (0.2126, 0.7152, 0.0722)


def word(*path):
    try:
        with open(os.path.join(*path), encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return None


def number(*path):
    try:
        return abs(int(word(*path)))
    except (TypeError, ValueError):
        return None


def supplies():
    """The device's own; a controller's battery is there too, marked as another device's."""
    try:
        names = sorted(os.listdir(SUPPLIES))
    except OSError:
        return []
    all_ = [os.path.join(SUPPLIES, n) for n in names]
    return [s for s in all_ if word(s, "scope") != "Device"]


def batteries():
    return [s for s in supplies() if word(s, "type") == "Battery" and word(s, "present") != "0"]


def drawn():
    """Watts taken from the battery now; None when it isn't known, or on a charger."""
    if any(word(s, "online") not in (None, "0") for s in supplies() if word(s, "type") != "Battery"):
        return None
    total = 0
    for b in batteries():
        if word(b, "status") != "Discharging":
            continue
        micro = number(b, "power_now")
        if not micro:
            amps, volts = number(b, "current_now"), number(b, "voltage_now")
            micro = amps * volts / 1e6 if amps and volts else None
        if micro:
            total += micro / 1e6
    return total if 0.5 < total < 300 else None


def capacity(b, which):
    """Watt-hours; some batteries tell them, others tell ampere-hours."""
    energy = number(b, "energy_" + which)
    if energy:
        return energy / 1e6
    charge, volts = number(b, "charge_" + which), number(b, "voltage_min_design")
    return charge * volts / 1e12 if charge and volts else None


def battery():
    """Only what the device tells: anything else is None."""
    all_ = batteries()
    if not all_:
        return None

    def whole(which):
        parts = [capacity(b, which) for b in all_]
        return sum(parts) if all(parts) else None

    full, design = whole("full"), whole("full_design")
    health = full / design if full and design else None
    if health is None and len(all_) == 1:  # the share is known without the volts
        now, new = number(all_[0], "charge_full"), number(all_[0], "charge_full_design")
        health = now / new if now and new else None
    cycles = max((number(b, "cycle_count") or 0 for b in all_), default=0)
    return {"full": full, "design": design, "health": health, "cycles": cycles or None}


def space(path):
    try:
        disk = shutil.disk_usage(path)
        return {"free": disk.free, "total": disk.total} if disk.total else None
    except OSError:
        return None


def sd_card():
    for line in (word(MOUNTS) or "").splitlines():
        part = line.split()
        disk = re.match(r"/dev/(mmcblk\d+)", part[0]) if len(part) > 1 else None
        # The smallest Steam Deck's own storage has the same kind of name, but another type.
        if disk and word(BLOCKS, disk[1], "device", "type") == "SD":
            return space(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), part[1]))
    return None


def screen():
    """Whether the picture is on an external display. None when no screen is on, or the device's own isn't among them."""
    try:
        names = sorted(os.listdir(SCREENS))
    except OSError:
        names = []
    # card1-eDP-1, card1-HDMI-A-1
    found = [(n.split("-", 1)[1], word(SCREENS, n, "enabled") == "enabled") for n in names
             if "-" in n and word(SCREENS, n, "status") == "connected"]
    own = [on for n, on in found if n.startswith(OWN)]
    others = [on for n, on in found if not n.startswith(OWN)]
    if not own:
        external = None
    elif any(others):
        external = True
    else:
        external = False if any(own) or not others else None
    return {"external": external, "report": ", ".join(f"{n} {'on' if on else 'off'}" for n, on in found) or "none"}


def clocks():
    """The first stands still while the device sleeps, the second doesn't."""
    return time.monotonic(), time.clock_gettime(time.CLOCK_BOOTTIME)


class Recorder:
    def __init__(self):
        self.appid = 0
        self.task = None
        self.days = None  # {day: {appid: [seconds, joules]}}
        self.last = "none yet"

    def file(self):
        return os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "power.json")

    def all(self):
        if self.days is None:
            self.days = {}
            try:
                with open(self.file(), encoding="utf-8") as f:
                    for day, games in json.load(f)["days"].items():
                        self.days[day] = {str(int(g)): [float(s), float(j)] for g, (s, j) in games.items()}
            except FileNotFoundError:
                pass
            except Exception as e:  # damaged: from now on, then
                decky.logger.warning("power.json: %s", e)
        oldest = time.strftime("%Y-%m-%d", time.localtime(time.time() - KEEP_DAYS * 86400))
        self.days = {d: g for d, g in self.days.items() if d > oldest}
        return self.days

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.file()), exist_ok=True)
            with open(self.file() + ".new", "w", encoding="utf-8") as f:
                json.dump({"days": self.all()}, f)
            os.replace(self.file() + ".new", self.file())
        except OSError as e:
            decky.logger.warning("power.json: %s", e)

    def add(self, appid, seconds, watts):
        kept = self.all().setdefault(time.strftime("%Y-%m-%d"), {}).setdefault(str(appid), [0.0, 0.0])
        kept[0] += seconds
        kept[1] += seconds * watts

    async def record(self, appid):
        unsaved = 0
        mono, boot = clocks()
        try:
            while True:
                await asyncio.sleep(EVERY)
                before, (mono, boot) = (mono, boot), clocks()
                awake = mono - before[0]
                asleep = boot - before[1] - awake
                watts = drawn()
                self.last = f"{appid} " + ("just woken" if asleep > 1 else "on a charger, or not told" if watts is None else f"{watts:.1f} W")
                if watts is None or asleep > 1:
                    continue
                self.add(appid, min(awake, 2 * EVERY), watts)
                unsaved += 1
                if unsaved >= SAVE_AFTER:
                    self.save()
                    unsaved = 0
        except Exception as e:
            decky.logger.error("power: %s", e)
        finally:
            if unsaved:
                self.save()

    async def play(self, appid):
        """0: nothing runs."""
        if appid == self.appid and (not appid or (self.task and not self.task.done())):
            return
        await self.stop()
        self.appid = appid
        if appid:
            self.task = asyncio.create_task(self.record(appid))

    async def stop(self):
        self.appid = 0
        task, self.task = self.task, None
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    def heaviest(self):
        games = {}
        for day in self.all().values():
            for g, (seconds, joules) in day.items():
                was = games.setdefault(g, [0.0, 0.0])
                was[0] += seconds
                was[1] += joules
        listed = [{"appid": int(g), "watts": j / s} for g, (s, j) in games.items() if s >= ENOUGH]
        return sorted(listed, key=lambda g: -g["watts"])


recorder = Recorder()


def table(saturation, contrast):
    """A .cube file, red changing fastest: what each colour becomes. Both in percent, 100 changes nothing."""
    s, c = saturation / 100, contrast / 100
    steps = [i / (GRID - 1) for i in range(GRID)]
    lines = [f"LUT_3D_SIZE {GRID}"]
    for b in steps:
        for g in steps:
            for r in steps:
                grey = LUMA[0] * r + LUMA[1] * g + LUMA[2] * b
                lines.append(" ".join(f"{min(1, max(0, (grey + (v - grey) * s - 0.5) * c + 0.5)):.5f}" for v in (r, g, b)))
    return "\n".join(lines) + "\n"


class Colours:
    """Gives gamescope, which draws the whole screen in Gaming Mode, a table of colours. It's for the normal picture only, not for HDR. While
    it's off, gamescope isn't touched."""

    def __init__(self):
        self.want = None  # (saturation, contrast)
        self.given = False  # gamescope has our table
        self.seen = None
        self.task = None
        self.lock = asyncio.Lock()
        self.report = "off"

    def file(self):
        return os.path.join(decky.DECKY_PLUGIN_RUNTIME_DIR, "screen.cube")

    def sessions(self):
        """Where gamescope listens, the one that draws the screen first: one started for a game gets a higher number."""
        folder = os.path.join(RUNTIME, str(os.stat(decky.DECKY_USER_HOME).st_uid))
        try:
            names = [n for n in os.listdir(folder) if re.fullmatch(r"gamescope-\d+", n)]
        except OSError:
            names = []
        return folder, sorted(names, key=lambda n: int(n.split("-")[1]))

    def state(self):
        """Another one: gamescope was started again."""
        folder, names = self.sessions()
        found = []
        for n in names:
            try:
                s = os.stat(os.path.join(folder, n))
                found.append((n, s.st_ino, s.st_ctime_ns))
            except OSError:
                pass
        return found

    async def tell(self, *words):
        folder, names = self.sessions()
        if not names:
            self.report = "gamescope isn't running"
            return False
        env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}  # Decky's own libraries don't fit it
        env["PATH"] = env.get("PATH", "") + ":/usr/bin:/usr/local/bin"
        program = shutil.which("gamescopectl", path=env["PATH"])
        if not program:
            self.report = "no gamescopectl"
            return False
        for name in names:
            env.update(XDG_RUNTIME_DIR=folder, GAMESCOPE_WAYLAND_DISPLAY=name)
            process = None
            try:
                process = await asyncio.create_subprocess_exec(program, *words, env=env, stdin=asyncio.subprocess.DEVNULL,
                                                               stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
                said, _ = await asyncio.wait_for(process.communicate(), 3)
                if process.returncode == 0:
                    self.report = f"{words[0]} on {name}"
                    return True
                self.report = f"{words[0]} on {name}: {process.returncode} {said.decode(errors='replace').strip()[:200]}"
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                self.report = f"{words[0]} on {name}: no answer"
            except OSError as e:
                self.report = f"{words[0]}: {e}"
        return False

    async def give(self):
        """Call it with the lock."""
        if self.want in (None, (100, 100)):
            if not self.given:
                self.report = "off" if self.want is None else "on, nothing to change"
                return True
            self.given = not await self.tell("unset_look")
            if not self.given:
                self.forget()
            return not self.given
        self.seen = self.state()
        try:
            os.makedirs(os.path.dirname(self.file()), exist_ok=True)
            with open(self.file() + ".new", "w", encoding="utf-8") as f:
                f.write(table(*self.want))
            os.replace(self.file() + ".new", self.file())
        except OSError as e:
            self.report = f"screen.cube: {e}"
            return False
        try:
            done = await self.tell("set_look", self.file())
        except asyncio.CancelledError:
            self.given = True  # it may have it
            raise
        self.given = self.given or done
        if not done:
            self.seen = None  # again at the next look
        return done

    def forget(self):
        try:
            os.remove(self.file())
        except OSError:
            pass

    async def set(self, on, saturation, contrast):
        self.want = (min(200, max(50, int(saturation))), min(120, max(80, int(contrast)))) if on else None
        async with self.lock:  # the last one asked for wins
            done = await self.give()
        if on and not self.task:
            self.task = asyncio.create_task(self.follow())
        elif not on:
            await self.stop()
        return {"ok": done, "report": self.report}

    async def follow(self):
        """A restart of gamescope loses the table; after sleep it's given again to be sure."""
        mono, boot = clocks()
        while True:
            await asyncio.sleep(LOOK_AGAIN)
            before, (mono, boot) = (mono, boot), clocks()
            slept = (boot - before[1]) - (mono - before[0]) > 1
            try:
                async with self.lock:
                    if self.want not in (None, (100, 100)) and (slept or self.state() != self.seen):
                        await self.give()
            except Exception as e:
                decky.logger.error("colours: %s", e)

    async def stop(self):
        task, self.task = self.task, None
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def left(self):
        """The table is still there when we were stopped without a chance to take it back."""
        async with self.lock:
            if os.path.exists(self.file()) and not self.given:
                await self.tell("unset_look")
                self.forget()

    async def end(self):
        await self.stop()
        self.want = None
        async with self.lock:
            await self.give()


colours = Colours()


class Plugin:
    async def _main(self):
        await colours.left()

    async def colours(self, on, saturation, contrast):
        return await colours.set(on, saturation, contrast)

    async def playing(self, appid):
        await recorder.play(int(appid or 0))

    async def screen(self):
        return screen()

    async def device(self):
        told = ", ".join(f"{os.path.basename(b)} {word(b, 'status')}: " + " ".join(
            n for n in ("power_now", "current_now", "voltage_now", "voltage_min_design", "energy_full", "energy_full_design", "charge_full",
                        "charge_full_design", "cycle_count") if number(b, n) is not None) for b in batteries())
        return {"games": recorder.heaviest(), "battery": battery(), "internal": space(decky.DECKY_USER_HOME), "sd": sd_card(),
                "report": f"{told or 'no battery'}; last reading {recorder.last}"}

    async def _unload(self):
        await recorder.stop()
        await colours.end()
