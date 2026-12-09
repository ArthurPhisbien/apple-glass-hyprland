"""Tests for the shared preview preferences, GTK callbacks and live refresh."""
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import matiere
import rapide
import reglages
from test_reglages import Library

class Panels(TestCase):
    def test_quick_material_shares_controls_with_settings_in_both_renderers(self):
        for gpu in (True,False):
            original=reglages.DEFAULTS
            changed=dict(original,arrondi=12,transparence=45,reflets=0,nettete=24)
            for surface in ('panel','quick'):
                a=matiere.css(original,surface,live=gpu)
                b=matiere.css(changed,surface,live=gpu)
                self.assertNotEqual(a,b)
                self.assertIn('border-radius: 12px',b)
            quick=rapide.popup_style('',changed,gpu=gpu)
            self.assertIn('window#apple-quick.background',quick)
            self.assertNotIn('url(',quick)

    def test_old_preferences_migrate_and_snow_boolean_round_trips(self):
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/'reglages.json'
            session.write_text('{"clear":false,"arrondi":99,"neige":0}')
            self.assertEqual(reglages.read(session)['nettete'],0)
            self.assertEqual(reglages.read(session)['arrondi'],34)
            self.assertTrue(reglages.read(session)['neige'])
            reglages.write(session,dict(reglages.DEFAULTS,neige=False))
            self.assertFalse(reglages.read(session)['neige'])
            self.assertFalse(reglages.snow_enabled(reglages.DEFAULTS,False))

    def test_open_popup_follows_preferences_without_remapping(self):
        log=[]
        class MainLoop:
            def __call__(self,*args):
                pulse=next(args[1] for name,args in log if name=='g_timeout_add')
                pulse(None)
                reglages.write(session,dict(reglages.DEFAULTS,arrondi=9,espacement=6,neige=False))
                pulse(None)
                pulse(None)
        class Driver(Library):
            def __getattr__(self,name):
                return MainLoop() if name=='gtk_main' else super().__getattr__(name)
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/'reglages.json'
            reglages.write(session,reglages.DEFAULTS)
            with patch.dict(rapide.os.environ,{'APPLE_GLASS_GPU':'0','APPLE_GLASS_SNOW_AVAILABLE':'0'}), patch.object(rapide.C,'CDLL',side_effect=lambda _:Driver(log)), patch.object(rapide,'fetch',return_value=('Wi-Fi activé',True,None)):
                rapide.popup(session,Path(d)/'rapide.json',('wifi','id'))
        css=[args[1].decode() for name,args in log if name=='gtk_css_provider_load_from_data']
        self.assertEqual(len(css),2)
        self.assertIn('border-radius: 26px',css[0])
        self.assertIn('border-radius: 9px',css[1])
        self.assertEqual([args[1] for name,args in log if name=='gtk_box_set_spacing'],[10,14])
        self.assertEqual(sum(name=='gtk_window_new' for name,_ in log),1)

    def test_settings_switch_saves_and_reset_restores_snow(self):
        log=[]
        active=[True]
        class Driver(Library):
            def __getattr__(self,name):
                if name=='gtk_toggle_button_get_active': return lambda *_: active[0]
                if name=='gtk_toggle_button_set_active':
                    return lambda _,value: active.__setitem__(0,bool(value))
                if name=='gtk_main':
                    def loop():
                        callback=next(args[2] for key,args in log if key=='g_signal_connect_data' and args[1]==b'toggled')
                        active[0]=False
                        callback(None,None)
                        self_case.assertFalse(reglages.read(session)['neige'])
                        reset=next(args[2] for key,args in log if key=='g_signal_connect_data' and args[1]==b'clicked')
                        reset(None,None)
                        self_case.assertTrue(reglages.read(session)['neige'])
                    return loop
                return super().__getattr__(name)
        self_case=self
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/'reglages.json'
            reglages.write(session,reglages.DEFAULTS)
            with patch.dict(reglages.os.environ,{'APPLE_GLASS_SNOW_AVAILABLE':'1','APPLE_GLASS_LENS':'0','APPLE_GLASS_GPU':'0'}),patch.object(reglages.C,'CDLL',side_effect=lambda _:Driver(log)):
                reglages.panel(session)
        self.assertIn(('gtk_check_button_new_with_label',(b'Afficher la neige',)),log)

    def test_no_snow_on_quick_panels_when_disabled_even_with_gpu(self):
        for gpu in (True,False):
            for value in (True,False):
                for seasonal in (True,False):
                    css=rapide.popup_style('',dict(reglages.DEFAULTS,neige=value),gpu=gpu,seasonal=seasonal)
                    self.assertEqual('neige-deposee.svg' in css,value and seasonal)
                    self.assertEqual('glass-popup-depot' in css,value and seasonal)

    def test_preview_starts_and_stops_snow_without_restarting_waybar(self):
        import signal
        import profil
        from contextlib import ExitStack

        screen=dict(name='DP-1',focused=True,x=0,y=0,width=1920,height=1080)
        handlers={}
        calls=[]
        stage=0
        clock=100.
        paths={}
        def launch(args,**kw):
            class Child:
                def poll(self): return None
                def terminate(self): calls.append(('stop',kind))
                def wait(self,**_): pass
            if args[0]=='waybar':
                css=Path(args[-1])
                kind=css.stem
                paths[kind]=css
                paths['settings']=Path(kw['env']['APPLE_GLASS_SESSION'])
            else:
                self.assertEqual(Path(args[1]).name,'noel.py')
                kind='snow'
            calls.append(('start',kind))
            return Child()
        def now_sleep(seconds):
            nonlocal clock
            clock+=seconds
        def ipc(_,request):
            nonlocal stage
            if request=='monitors': return [screen]
            if request=='activewindow': return {'fullscreen':0}
            if request=='cursorpos':
                expected=stage==1
                self.assertEqual('neige-deposee.svg' in paths['dock'].read_text(),expected)
                self.assertIn('guirlande-neon.svg',paths['haut'].read_text())
                if stage==2:
                    handlers[signal.SIGINT](signal.SIGINT,None)
                else:
                    reglages.write(paths['settings'],dict(reglages.DEFAULTS,neige=not expected))
                stage+=1
                return dict(x=480,y=400)
            self.fail(f'unexpected request: {request}')
        with tempfile.TemporaryDirectory() as d,ExitStack() as stack:
            stack.enter_context(patch.dict(profil.os.environ,{'XDG_STATE_HOME':d}))
            for obj,name,kwargs in [
                (profil,'original_waybar',{'return_value':[]}),
                (profil.signal,'signal',{'side_effect':lambda n,f: handlers.update({n:f})}),
                (profil.subprocess,'Popen',{'side_effect':launch}),
                (profil,'ipc',{'side_effect':ipc}),
                (profil.fenetres,'start',{'return_value':None}),
                (profil.fenetres,'dock_effect',{}),
                (profil.fenetres,'tiled_edges',{}),
                (profil.time,'sleep',{'side_effect':now_sleep}),
                (profil.time,'monotonic',{'side_effect':lambda:clock}),
            ]:
                stack.enter_context(patch.object(obj,name,**kwargs))
            state=Path(d)/'arch-apple-glass'
            state.mkdir()
            prefs=state/'dock-reglages.json'
            reglages.write(prefs,dict(reglages.DEFAULTS,neige=False))
            profil.preview(None,[screen],'test',False,None,0,False,holiday=True)
            self.assertFalse(reglages.read(prefs)['neige'])
        self.assertEqual(stage,3)
        self.assertEqual(calls[:4],[('start','haut'),('start','dock'),('start','snow'),('stop','snow')])
