"""Run with: uv run python -m pixel   (set PIXOO_IP to drive the real display instead of the simulator)"""
import logging
import os
import subprocess
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from . import devtest, extras, fantasy, feeds, games, household, spotify, web
from .engine import DATA, Engine, Output, Settings

ROOT = Path(__file__).resolve().parent.parent


def load_env():
    """Read an untracked .env file on the Mac; on the NAS the variables come from Container Manager."""
    env = ROOT / '.env'
    if env.exists():
        for line in env.read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip())


def main():
    load_env()
    if sys.platform == 'darwin' and not os.environ.get('PIXEL_AWAKE'):  # once: a restart keeps the process id
        os.environ['PIXEL_AWAKE'] = '1'  # keep the Mac from idle-sleeping while the display runs (ends with it)
        subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(os.getpid())])
    (DATA / 'logs').mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s',
                        handlers=[logging.StreamHandler(),
                                  RotatingFileHandler(DATA / 'logs' / 'pixel.log', maxBytes=2_000_000, backupCount=5)])
    settings = Settings()
    store = household.Store()
    all_feeds = {**feeds.all_feeds(), **games.game_feeds(), **games.info_feeds(), **household.feeds(store),
                 'fantasy': fantasy.fantasy_feed(settings), 'hoops': fantasy.hoops_feed(settings)}
    all_feeds.update(extras.feeds(all_feeds, settings))
    all_feeds['fantasy_games'] = games.FantasyGames(all_feeds['fantasy'])
    all_feeds['spotify'] = spotify.spotify_feed()
    for f in all_feeds.values():
        f.start()
    engine = Engine(all_feeds, settings, store)
    web.serve(engine, int(os.environ.get('CONSOLE_PORT', 8064)))
    out = Output(os.environ.get('PIXOO_IP'))  # Tk simulator must live on the main thread on macOS
    engine.output = out  # the console shows whether the Pixoo is answering
    out.port = int(os.environ.get('CONSOLE_PORT', 8064))
    while True:
        if engine.device_test:  # a Phase 0 test from the console: it has the Pixoo to itself while it runs
            port = int(os.environ.get('CONSOLE_PORT', 8064))
            entries = devtest.run_all(out, port, engine.device_test) if engine.device_test in devtest.BATCHES else \
                [devtest.run(engine.device_test, out, port)]
            engine.device_results.update((e['test'], e) for e in entries)
            engine.device_test = None
        view = engine.tick()
        if engine.animation:
            start = out.play(*engine.animation, (engine.overlay or {}).get('alert', {}).get('kind', ''))
            if start and engine.overlay:
                engine.overlay['start'] = start  # line the console up with the Pixoo
            engine.animation = None
        out.show(view, engine.screen_on, engine.settings['brightness'], engine.motion, engine.intro)
        devtest.GIF_TEST.check(engine.now())
        time.sleep(0.05 if engine.overlay else 0.25)  # alerts play at 75 ms a frame


if __name__ == '__main__':
    main()
