import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import verrou_bind as v

class BindTests(unittest.TestCase):
    def setUp(self):
        self.rows=[]
        self.reloads=0
        self.code=[]
        self.old=None
        self.stack=[]
        for p in (patch.object(v.shutil,'which',return_value='/usr/bin/hyprlock'),
                  patch.object(v.subprocess,'run'),patch.object(v.fenetres,'ctl',self.ctl),
                  patch.object(v.fenetres,'apply_lua',self.apply)):
            p.start()
            self.addCleanup(p.stop)

    def ctl(self,*args):
        if args==('reload',):
            self.reloads+=1
            self.rows=[self.old] if self.old else []
            return 'ok'
        return json.dumps(self.rows)

    def apply(self,code):
        self.code.append(code)
        if 'hl.unbind(' in code:
            self.rows=[b for b in self.rows if b.get('submap','')=='extra']
        if 'hl.bind(' in code:
            if v.LABEL in code:
                self.rows.append({'modmask':64,'key':'L','description':v.LABEL})
            else:
                self.rows.append(self.old)

    def previous(self,**kw):
        self.old={'key':'l','modmask':64,'dispatcher':'exec','arg':'loginctl lock-session',**kw}
        self.rows=[self.old]
        return self.old

    def test_normal_then_restore_original(self):
        old=self.previous(release=True)
        s=v.install(Path("/tmp/mon thème"),"normal")
        self.assertIn('APPLE_GLASS_LOCK_MODE=normal',self.code[0])
        self.assertIn('release = true',self.code[0])
        self.assertIn("'/tmp/mon thème/verrouiller.sh'",self.code[0])
        self.assertIn('hl.unbind("SUPER + l")',self.code[0])
        v.restore(s)
        self.assertEqual(self.reloads,0)
        self.assertEqual(self.rows,[old])

    def test_noel_with_lua_callback_restores_via_reload(self):
        old=self.previous(dispatcher='lua',arg='')
        s=v.install(Path('/tmp/theme'),'noel')
        self.assertIn('APPLE_GLASS_LOCK_MODE=noel',self.code[0])
        v.restore(s)
        self.assertEqual(self.reloads,1)
        self.assertEqual(self.rows,[old])

    def test_no_hyprlock_keeps_previous_shortcut(self):
        old=self.previous()
        v.shutil.which.return_value=None
        with self.assertRaises(ValueError):
            v.install(Path('/tmp/theme'),'normal')
        self.assertFalse(self.code)
        self.assertEqual(self.rows,[old])

    def test_other_shortcuts_remain_untouched(self):
        old=self.previous()
        other={'key':'L','modmask':64,'submap':'extra'}
        self.rows.append(other)
        s=v.install(Path('/tmp/theme'),'normal')
        v.restore(s)
        self.assertCountEqual([id(b) for b in self.rows],[id(old),id(other)])

    def test_duplicate_bind_not_modified(self):
        old=self.previous()
        self.rows.append(dict(old))
        with self.assertRaises(ValueError):
            v.install(Path('/tmp/theme'),'normal')
        self.assertFalse(self.code)

    def test_theme_alone_removes_binding_cleanly(self):
        s=v.install(Path('/tmp/theme'),'noel')
        v.restore(s)
        self.assertFalse(self.rows)
        self.assertEqual(self.reloads,0)
