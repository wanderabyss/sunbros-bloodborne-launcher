# SPDX-License-Identifier: GPL-2.0-or-later
"""NG+7 world's 2x player weapons (scripts/ng7_weapons.py, mods.py): with the dump
(BB_TEST_GAME_DIR=<CUSA03173>), every weapon doubled but the Stormforged hammers and Bare Fists,
hunter NPCs' weapons as they were, and the layer on top of every other."""
from paths import ROOT
import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(ROOT / 'scripts'))
import enhancements  # noqa: E402
import mods  # noqa: E402
import ng7_weapons  # noqa: E402
from ng7_hammer import weapon as hammer  # noqa: E402
from fromsoft import Bnd4, dcx_compress, dcx_decompress  # noqa: E402

GAME = Path(os.environ['BB_TEST_GAME_DIR']) if os.environ.get('BB_TEST_GAME_DIR') else None
GAMEPARAM = Path('dvdroot_ps4') / hammer.GAMEPARAM
DAMAGE = ('attackBasePhysics', 'attackBaseMagic', 'attackBaseFire', 'attackBaseThunder')
HANDS = ('equip_Wep_Right_GenId', 'equip_Subwep_Right_GenId', 'equip_Wep_Left_GenId', 'equip_Subwep_Left_GenId')
BARE_FISTS = range(1000000, 1100000)    # the family, the empty hand of many hunters


def put(root, data):
    path = root / GAMEPARAM
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


class Params:
    def __init__(self, raw):
        from bbparam import Param, load_paramdefs
        defs = load_paramdefs()
        self.bnd = Bnd4(dcx_decompress(raw))

        def param(name, kind):
            return Param(self.bnd.files[self.bnd.index(name)], defs[kind])

        self.weapons = param('EquipParamWeapon.param', 'EQUIP_PARAM_WEAPON_ST')
        self.gems = param('WeaponGenParam.param', 'WEAPON_GEN_PARAM_ST')
        self.hunters = param('CharaInitParam.param', 'CHARACTER_INIT_PARAM')

    def damage(self, row):
        return tuple(self.weapons.get(row, field) for field in DAMAGE)


class StepTests(unittest.TestCase):
    """The mods.py step, without game data."""

    def test_off_without_ng_plus_7(self):
        with tempfile.TemporaryDirectory() as folder:
            layers = [('a mod', Path(folder) / 'mod')]
            put(layers[0][1], b'gameparam')
            self.assertEqual(mods.double_ng7_weapons(layers, Path(folder) / 'game', Path(folder) / 'out'), layers)
            self.assertFalse((Path(folder) / 'out').exists())

    def test_a_gameparam_it_cannot_read_leaves_the_layers(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            layers = [('ng-plus-7', folder / 'ng-plus-7')]
            put(layers[0][1], b'not a gameparam')
            stale = folder / 'out' / 'ng7-weapons'
            put(stale, b'from an earlier start')
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors):
                result = mods.double_ng7_weapons(layers, folder / 'game', folder / 'out')
            self.assertEqual(result, layers)
            self.assertIn('Mods: NG+7 weapons not doubled', errors.getvalue())
            self.assertFalse(stale.exists())
            self.assertTrue((folder / 'out').is_dir())


@unittest.skipUnless(GAME, 'BB_TEST_GAME_DIR is not set')
class GameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dvdroot = GAME / 'dvdroot_ps4'
        cls.vanilla = (dvdroot / hammer.GAMEPARAM).read_bytes()
        files = enhancements.ng7_chikage(dvdroot, ['pc_ng7_hammer', 'pc_ng7_chikage'])
        cls.arsenal = files[Path(hammer.GAMEPARAM)]
        cls.doubled_vanilla = ng7_weapons.make(dvdroot, cls.vanilla)
        cls.doubled_arsenal = ng7_weapons.make(dvdroot, cls.arsenal)

    def test_weapons_are_doubled(self):
        before, after = Params(self.vanilla), Params(self.doubled_vanilla)
        # Saw Cleaver and its +10, Hunter Pistol, Boom Hammer, Tonitrus, Holy Moonlight Sword (DLC).
        for row in (7000000, 7001000, 14000000, 28000000, 13001000, 26001000):
            self.assertTrue(any(before.damage(row)))
            self.assertEqual(after.damage(row), tuple(2 * v for v in before.damage(row)), row)
        self.assertEqual(after.damage(7000000), (180, 0, 0, 0))
        self.assertEqual(after.damage(28000000), (180, 0, 120, 0))
        for row in before.weapons.rows:
            factor = 1 if row in BARE_FISTS else 2
            self.assertEqual(after.damage(row), tuple(factor * v for v in before.damage(row)), row)
            for field, kind, offset, bit, _count in before.weapons.fields:
                if field not in DAMAGE and bit is None and kind != 'dummy8':
                    self.assertEqual(after.weapons.get(row, field), before.weapons.get(row, field))

    def test_bare_fists_are_left_alone(self):
        for raw, made in ((self.vanilla, self.doubled_vanilla), (self.arsenal, self.doubled_arsenal)):
            before, after = Params(raw), Params(made)
            fists = [row for row in before.weapons.rows if row in BARE_FISTS]
            self.assertIn(1000000, fists)
            self.assertTrue(any(before.damage(1000000)))
            for row in fists:
                self.assertEqual(after.weapons.rows[row], before.weapons.rows[row], row)
            # No copy of them either: hunters' fists stay the game's own rows.
            for row in set(after.weapons.rows) - set(before.weapons.rows):
                self.assertNotIn(row % 100_000_000, BARE_FISTS)
            held = 0
            for row in before.hunters.rows:
                for field in HANDS:
                    gem = before.hunters.get(row, field)
                    if gem in before.gems.rows and before.gems.get(gem, 'wepParamId') in BARE_FISTS:
                        self.assertEqual(after.hunters.get(row, field), gem, (row, field))
                        held += 1
            self.assertGreater(held, 300)

    def test_the_ports_weapons_are_doubled_but_the_stormforged_hammers(self):
        from ng7_chikage import weapon as bloodsworn
        from sojin import weapon as sojin
        from thunderwright import weapon as thunderwright
        before, after = Params(self.arsenal), Params(self.doubled_arsenal)
        for row in hammer.WEAPON_IDS:
            self.assertEqual(after.weapons.rows[row], before.weapons.rows[row])
        self.assertEqual((after.damage(2071000)[0], after.damage(2071000)[3]), (360, 264))
        for row in [*sojin.WEAPON_IDS, *thunderwright.WEAPON_IDS, *bloodsworn.WEAPON_IDS]:
            self.assertEqual(after.damage(row), tuple(2 * v for v in before.damage(row)), row)
        self.assertEqual((after.damage(2061000)[0], after.damage(2061000)[3]), (300, 220))

    def test_hunter_npcs_keep_their_weapons_stats(self):
        for raw, made in ((self.vanilla, self.doubled_vanilla), (self.arsenal, self.doubled_arsenal)):
            before, after = Params(raw), Params(made)
            repointed = dangling = 0
            for row in before.hunters.rows:
                for field in HANDS:
                    old, new = before.hunters.get(row, field), after.hunters.get(row, field)
                    if old not in before.gems.rows:
                        self.assertEqual(new, old)
                        self.assertNotIn(new, after.gems.rows)    # no clone took a dangling id
                        dangling += old > 0
                        continue
                    source = before.gems.get(old, 'wepParamId')
                    if source not in before.weapons.rows:    # the game's own dangling rows
                        self.assertEqual(new, old)
                        continue
                    weapon = after.gems.get(new, 'wepParamId')
                    self.assertEqual(after.weapons.rows[weapon], before.weapons.rows[source], (row, field))
                    repointed += old != new
                    self.assertLess(max(new, weapon), 0x10000000)
                self.assertEqual(after.hunters.get(row, 'equip_Wep_Body_GenId'),
                                 before.hunters.get(row, 'equip_Wep_Body_GenId'))
            self.assertGreater(repointed, 1000)
            self.assertGreater(dangling, 0)
            # The weapons players get keep their ids: shops, item lots and every other file.
            for name in before.bnd.names:
                if not name.endswith(('EquipParamWeapon.param', 'WeaponGenParam.param', 'CharaInitParam.param')):
                    self.assertEqual(before.bnd.files[before.bnd.index(name)],
                                     after.bnd.files[after.bnd.index(name)], name)
            for row in before.gems.rows:
                self.assertEqual(after.gems.rows[row], before.gems.rows[row])

    def test_verify_refuses_a_hunter_left_on_a_doubled_weapon(self):
        gp = Bnd4(dcx_decompress(self.doubled_vanilla))
        index = gp.index('CharaInitParam.param')
        original = Bnd4(dcx_decompress(self.vanilla))
        gp.files[index] = original.files[original.index('CharaInitParam.param')]
        with self.assertRaises(ng7_weapons.Ng7WeaponsError):
            ng7_weapons.verify(self.vanilla, dcx_compress(gp.to_bytes(), self.vanilla))

    def test_overflow_is_refused(self):
        from bbparam import Param, load_paramdefs
        gp = Bnd4(dcx_decompress(self.vanilla))
        index = gp.index('EquipParamWeapon.param')
        weapons = Param(gp.files[index], load_paramdefs()['EQUIP_PARAM_WEAPON_ST'])
        weapons.set(7000000, 'attackBasePhysics', 40000)
        gp.files[index] = weapons.to_bytes()
        with self.assertRaises(ng7_weapons.Ng7WeaponsError):
            ng7_weapons.transform(dcx_compress(gp.to_bytes(), self.vanilla))

    def start(self, folder, *extra):
        """mods.py as run.py calls it; returns (what is over the game, its messages)."""
        listing = folder / 'out' / 'mod-files.txt'
        result = subprocess.run(
            [sys.executable, str(ROOT / 'scripts' / 'mods.py'), str(folder / 'game'), '--out', str(folder / 'out'),
             '--layer-file', str(listing), '--mods-dir', str(folder / 'mods'), *extra],
            capture_output=True, text=True, check=True)
        lines = listing.read_text(encoding='utf-8').splitlines() if listing.is_file() else []
        return dict(line.split('\t') for line in lines), result.stderr

    def test_mods_puts_it_on_top_and_reuses_it(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder).resolve()
            game = folder / 'game'
            put(game, self.vanilla)
            (game / 'dvdroot_ps4' / 'paramdef').mkdir()
            shutil.copy(GAME / 'dvdroot_ps4' / 'paramdef' / 'paramdef.paramdefbnd.dcx',
                        game / 'dvdroot_ps4' / 'paramdef')
            mod = put(folder / 'mods' / 'ShopEdit', self.arsenal)    # a mod's own gameparam
            feature = folder / 'ng-plus-7'
            (feature / 'dvdroot_ps4' / 'event').mkdir(parents=True)
            (feature / 'dvdroot_ps4' / 'event' / 'm21_00_00_00.emevd.dcx').write_bytes(b'script')
            key = GAMEPARAM.as_posix()
            made = folder / 'out' / 'ng7-weapons' / GAMEPARAM
            # NG+7 world off: the mod's gameparam, no layer of ours.
            over, _messages = self.start(folder)
            self.assertEqual(Path(over[key]), mod)
            self.assertFalse(made.exists())
            # On, with the player's mods on and off.
            for enabled, source in (('1', self.arsenal), ('0', self.vanilla)):
                over, messages = self.start(folder, '--generated', str(feature), '--enabled', enabled)
                self.assertEqual(Path(over[key]), made, messages)
                self.assertIn('Mods: NG+7 world: every weapon deals 2x damage', messages)
                self.assertEqual(Params(made.read_bytes()).damage(7000000),
                                 tuple(2 * v for v in Params(source).damage(7000000)))
                first = made.stat().st_mtime_ns
                over, messages = self.start(folder, '--generated', str(feature), '--enabled', enabled)
                self.assertEqual(Path(over[key]), made)
                self.assertNotIn('2x damage', messages)
                self.assertEqual(made.stat().st_mtime_ns, first)
            self.assertEqual(mod.read_bytes(), self.arsenal)
            self.assertEqual((game / GAMEPARAM).read_bytes(), self.vanilla)

    def test_doubles_the_capped_gameparam_of_ng_plus_7(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            capped = enhancements.capped_attack(self.vanilla, 1.5)
            put(folder / 'ng-plus-7', capped)
            layers = [('ng-plus-7', folder / 'ng-plus-7')]
            with contextlib.redirect_stderr(io.StringIO()):
                result = mods.double_ng7_weapons(layers, GAME, folder / 'out')
            self.assertEqual([name for name, _root in result], ['ng-plus-7', 'ng7-weapons'])
            made = Bnd4(dcx_decompress((result[1][1] / GAMEPARAM).read_bytes()))
            below = Bnd4(dcx_decompress(capped))
            self.assertEqual(made.files[made.index('SpEffectParam.param')],
                             below.files[below.index('SpEffectParam.param')])


if __name__ == '__main__':
    unittest.main()
