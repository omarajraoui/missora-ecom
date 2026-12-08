import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from src import compiler


class CompilerSecurityTests(unittest.TestCase):
    def test_explicit_environment_and_limits(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'cv.tex'
            source.with_suffix('.pdf').write_bytes(b'%PDF-test')
            def run(*args, **kwargs):
                env = kwargs['env']
                self.assertTrue(Path(env['HOME']).is_dir())
                self.assertNotEqual(env['HOME'], os.environ.get('HOME'))
                self.assertFalse(any(any(term in key.upper() for term in ('KEY', 'SECRET', 'TOKEN')) for key in env))
                self.assertEqual(env['openin_any'], 'p')
                self.assertEqual(env['openout_any'], 'p')
                self.assertNotIn('TEXINPUTS', env)
                self.assertIs(kwargs['preexec_fn'], compiler._latex_limits)
                self.assertIn('-no-shell-escape', args[0])
                self.assertEqual(kwargs['timeout'], 90)
                return Mock(returncode=0)
            with patch.dict(os.environ, PRIVATE_KEY='fixture', API_SECRET='fixture', ACCESS_TOKEN='fixture', TEXINPUTS='/private'), patch('src.compiler.subprocess.run', side_effect=run) as proc:
                compiler._run_pdflatex(str(source), folder, passes=2)
                self.assertEqual(proc.call_count, 2)
                home = proc.call_args.kwargs['env']['HOME']
            self.assertFalse(Path(home).exists())

    def test_child_limits_are_actually_applied(self):
        result = subprocess.run([os.sys.executable, '-c',
            'import json,resource; print(json.dumps([resource.getrlimit(k) for k in '
            '(resource.RLIMIT_AS,resource.RLIMIT_CPU,resource.RLIMIT_FSIZE,resource.RLIMIT_NPROC)]))'],
            preexec_fn=compiler._latex_limits, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), [[1024**3]*2, [60]*2, [50*1024**2]*2, [512]*2])

    def test_one_compile_at_a_time_and_slot_released_after_error(self):
        active = 0
        peak = 0
        lock = threading.Lock()
        entered = threading.Event()
        release = threading.Event()
        failures = []
        def run(*args, **kwargs):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            entered.set()
            release.wait(3)
            with lock:
                active -= 1
            return Mock(returncode=0)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'cv.tex'
            source.with_suffix('.pdf').write_bytes(b'%PDF-test')
            def compile_one():
                try:
                    compiler._run_pdflatex(str(source), folder)
                except Exception as error:
                    failures.append(error)
            with patch.object(compiler, '_COMPILE_SLOTS', threading.BoundedSemaphore(1)), patch('src.compiler.subprocess.run', side_effect=run):
                threads = [threading.Thread(target=compile_one) for _ in range(3)]
                for thread in threads:
                    thread.start()
                self.assertTrue(entered.wait(3))
                self.assertEqual(peak, 1)
                release.set()
                for thread in threads:
                    thread.join(5)
                    self.assertFalse(thread.is_alive())
                self.assertEqual(peak, 1)
                self.assertEqual(failures, [])
            with patch.object(compiler, '_COMPILE_SLOTS', threading.BoundedSemaphore(1)) as slots:
                with patch('src.compiler.subprocess.run', side_effect=subprocess.TimeoutExpired('pdflatex', 90)):
                    self.assertRaises(subprocess.TimeoutExpired, compiler._run_pdflatex, str(source), folder)
                self.assertTrue(slots.acquire(blocking=False))
                slots.release()

    @unittest.skipUnless(shutil.which('pdflatex'), 'pdflatex absent')
    def test_master_template_compiles_via_normal_path(self):
        truth = json.loads(Path('data/truth.json').read_text())
        from src.fallback_cv import build_inspo
        inspo = build_inspo({'title': 'Développeur Java', 'contract': 'Freelance'}, truth)
        with tempfile.TemporaryDirectory() as folder:
            pdf = compiler.compile_cv(truth, inspo['analysis'], inspo['adapted_bullets'], folder)
            self.assertTrue(Path(pdf).read_bytes().startswith(b'%PDF-'))
