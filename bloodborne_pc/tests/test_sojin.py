# SPDX-License-Identifier: GPL-2.0-or-later
"""Sojin Chikage (scripts/sojin): the save converter's ids, the shop ranges and, with the dump
(BB_TEST_GAME_DIR=<CUSA03173>), the weapon's files and their merge into another gameparam."""
from paths import ROOT
import os
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(ROOT / 'scripts'))
from sojin import save_tool, weapon  # noqa: E402
import enhancements  # noqa: E402
from fromsoft import Bnd4, dcx_decompress  # noqa: E402

GAME = Path(os.environ['BB_TEST_GAME_DIR']) if os.environ.get('BB_TEST_GAME_DIR') else None

# Elden Ring-style bleed (2026-11-28): every twin cut adds 40 to the bleed meter and a proc takes
# 10 % of max HP + 300; Bankai adds 10 a hit, Crimson Moon 40.
BLEED_ROWS = {2030031: 40, 2030032: 40, 2030104: 10, 2030132: 40}
LOSS_RATE, LOSS_POINT = 10.0, 300
DAMAGE_FIELDS = ('atkPhysCorrection', 'atkMagCorrection', 'atkFireCorrection', 'atkThunCorrection')
POISE_FIELDS = ('atkStamCorrection', 'atkSuperArmorCorrection')


def params_of(gameparam):
    """The Sojin's params of a built (or the dump's) gameparam.parambnd.dcx, by short name."""
    from bbparam import Param, load_paramdefs
    gp, defs = Bnd4(dcx_decompress(gameparam)), load_paramdefs()
    return {name.split('.')[0]: Param(gp.files[gp.index(name)], defs[st]) for name, st in weapon.PARAMS}


class SaveToolTests(unittest.TestCase):
    def test_every_weapon_becomes_its_own_chikage(self):
        self.assertEqual(save_tool.target(2040000), 2000000)    # Sojin Chikage -> Chikage
        self.assertEqual(save_tool.target(2050300), 2010300)    # Uncanny +3 -> Uncanny Chikage +3
        self.assertEqual(save_tool.target(2031000), 2021000)    # Lost +10 -> Lost Chikage +10
        self.assertEqual(set(save_tool.SOJIN), weapon.WEAPON_IDS)
        self.assertEqual(save_tool.target_sort(2050300), 55203)

    def test_only_exact_weapon_ids_count(self):
        # A save holds 2050495 in unrelated data: it is not a weapon id and must not block a conversion.
        data = b'\0' * 8 + struct.pack('<I', 2050495) + b'\0' * 4 + struct.pack('<I', 2050100) + b'\0' * 4
        self.assertEqual(save_tool.find_values(data), [16])

    def test_sort_parts_of_old_and_new_ids(self):
        # 55400 + level: the stand-alone mod's Lost Sojin Chikage, now Sojin Chikage's.
        for sort in (55400, 55410, 55420, 55440, 55450):
            self.assertIn(save_tool.sort_part(sort), save_tool.SOJIN_SORT_PARTS)


class FeatureTests(unittest.TestCase):
    def test_switch_and_maker(self):
        # Hunter's Arsenal (both new weapons) keeps the Sojin Chikage's key, so the switch carries over.
        self.assertEqual(enhancements.FEATURES['pc_sojin_chikage'][:2], ('BB_PC_SOJIN', 'hunters-arsenal'))
        self.assertIn('pc_sojin_chikage', enhancements.MAKERS)
        self.assertEqual(enhancements.enabled({}, {'BB_PC_SOJIN': '1'}), ['pc_sojin_chikage'])
        self.assertNotIn('pc_sojin_chikage', enhancements.enabled({}, {}))

    def test_the_three_weapons(self):
        self.assertEqual([v[0] for v in weapon.VARIANTS],
                         ['Sojin Chikage', 'Uncanny Sojin Chikage', 'Lost Sojin Chikage'])
        self.assertEqual(weapon.PRICE, 10000)
        self.assertEqual(len(weapon.WEAPON_IDS), 33)
        self.assertIn(2030000, weapon.WEAPON_IDS)    # the stand-alone mod's ids stay


@unittest.skipUnless(GAME, 'BB_TEST_GAME_DIR is not set')
class GameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dvdroot = GAME / 'dvdroot_ps4'
        weapon.set_game(cls.dvdroot)

    def test_the_game_shop_has_five_price_stages(self):
        talk = (self.dvdroot / weapon.TALK).read_bytes()
        self.assertEqual(weapon.shop_ranges(talk), [(100000 + 10000 * k, 109999 + 10000 * k) for k in range(5)])

    def test_files_are_made_and_checked(self):
        files = weapon.make(self.dvdroot)   # make() runs verify() on what it made
        self.assertIn(weapon.GAMEPARAM, files)
        self.assertIn('chr/c0000.anibnd.dcx', files)
        self.assertIn('msg/engus/item.msgbnd.dcx', files)
        self.assertTrue(weapon.has_weapon(files[weapon.GAMEPARAM]))
        self.assertFalse(weapon.has_weapon((self.dvdroot / weapon.GAMEPARAM).read_bytes()))
        with self.assertRaises(weapon.SojinError):   # rows that are there already are never doubled
            weapon.add_params(files[weapon.GAMEPARAM], (self.dvdroot / weapon.TALK).read_bytes())

    @classmethod
    def built(cls):
        """The params weapon.make() builds from the dump, as the launcher's layer has them."""
        if not hasattr(cls, '_built'):
            cls._built = params_of(weapon.make(cls.dvdroot)[weapon.GAMEPARAM])
        return cls._built

    def test_twin_cuts_fill_the_bleed_meter_and_a_proc_takes_a_chunk(self):
        sp = self.built()['SpEffectParam']
        for rid, bleed in BLEED_ROWS.items():
            self.assertEqual(sp.get(rid, 'registBlood'), bleed, rid)
            self.assertAlmostEqual(sp.get(rid, 'changeHpRate'), LOSS_RATE, places=4, msg=rid)
            self.assertEqual(sp.get(rid, 'changeHpPoint'), LOSS_POINT, rid)
        for rid in (2030031, 2030032):   # the Chikage's blood hit with only the build-up and the flat loss changed
            diff = {f for f, v in sp.dump(6400).items() if sp.dump(rid)[f] != v}
            self.assertEqual(diff, {'registBlood', 'changeHpPoint'}, rid)
        self.assertEqual((sp.get(6400, 'registBlood'), sp.get(6400, 'changeHpPoint')), (30, 100))   # the Chikage's own
        bleeding = sorted(r for r in sp.rows if 2030000 <= r <= 2030999 and sp.get(r, 'registBlood') > 0)
        self.assertEqual(bleeding, sorted(BLEED_ROWS))

    def test_every_twin_cut_carries_the_bleed_and_counts_bloodtinge(self):
        p = self.built()
        b, a, bl = p['BehaviorParam_PC'], p['AtkParam_Pc'], p['Bullet']
        cuts = 0
        for r in b.rows:   # attack behaviours only: the Crescent (591) and the shockwave fire bullets
            if b.get(r, 'variationId') != weapon.VAR or b.get(r, 'refType') != 0:
                continue
            judge, atk = b.get(r, 'behaviorJudgeId'), b.get(r, 'refId')
            if not weapon.bleeds(judge):
                self.assertNotIn(a.get(atk, 'spEffectId1'), BLEED_ROWS, judge)
                continue
            cuts += 1
            self.assertEqual(a.get(atk, 'spEffectId1'), 2030032 if judge in (790, 795) else 2030031, judge)
            if judge not in (790, 795):   # the cut back to the katana keeps its own attribute
                self.assertEqual(a.get(atk, 'atkAttribute'), weapon.BLOOD_ATTRIBUTE, judge)
        self.assertEqual(cuts, 27)
        self.assertEqual([bl.get(r, 'spEffectId0') for r in (2030010, 2030011)], [2030031, 2030031])

    def test_twin_damage_is_72_percent_of_blade_of_mercy_and_poise_65(self):
        a = self.built()['AtkParam_Pc']
        mercy = params_of((self.dvdroot / weapon.GAMEPARAM).read_bytes())['AtkParam_Pc']
        for twin, source in ((2030400, 400400), (2030500, 400500)):   # R1 and R2, from Blade of Mercy's
            for f in DAMAGE_FIELDS:
                self.assertEqual(a.get(twin, f), int(mercy.get(source, f) * 0.72 + 0.5), (twin, f))
            for f in POISE_FIELDS:
                self.assertEqual(a.get(twin, f), int(mercy.get(source, f) * 0.65 + 0.5), (twin, f))
        self.assertEqual(a.get(2030400, 'atkPhysCorrection'), 65)

    def test_the_twin_blades_cost_the_wielder_no_hp_while_drawn(self):
        # 2026-11-29: no resident drain on any Sojin
        # weapon (Blade of Mercy has none either), and no Sojin effect hurts the wielder over time.
        # Bankai's, Crimson Moon's and Blood Ward's costs are instant (effectEndurance 0) and stay.
        p = self.built()
        w, sp = p['EquipParamWeapon'], p['SpEffectParam']
        resident = ('residentSpEffectId', 'residentSpEffectId1', 'residentSpEffectId2')
        for wid in sorted(weapon.WEAPON_IDS):
            self.assertEqual([w.get(wid, f) for f in resident], [-1, -1, -1], wid)
        self.assertNotIn(2030030, sp.rows)
        over_time = [r for r in sp.rows if 2030000 <= r <= 2030999 and sp.get(r, 'changeHpRate') > 0
                     and sp.get(r, 'effectEndurance') != 0 and sp.get(r, 'registBlood') == 0]
        self.assertEqual(over_time, [])

    def test_the_abilities_self_test_passes(self):
        import abilities   # sojin/ is on the path once weapon is imported, as weapon.py imports it
        abilities.self_test()


if __name__ == '__main__':
    unittest.main()
