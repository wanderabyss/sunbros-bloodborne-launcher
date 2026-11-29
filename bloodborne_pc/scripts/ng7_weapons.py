# SPDX-License-Identifier: GPL-2.0-or-later
"""NG+7 world's weapons: every player weapon at twice its base attack (physical, arcane, fire and
bolt), the game's melee weapons and firearms and the port's added ones, but not the Stormforged
hammers, whose own rows are already doubled (ng7_hammer/weapon.py). Bare Fists are no weapon and
may be what the game takes for an empty hand: neither doubled nor copied.

Hunter NPCs, hostile and summoned, must not get stronger. They take their weapons from CharaInitParam
equip_*_GenId, a WeaponGenParam row, whose wepParamId names the EquipParamWeapon row. For each of
those that would be doubled, a copy of the weapon row with the original attack and a copy of the gem
row naming it are added under free ids, and the CharaInitParam field is pointed at the copy. Shops
and item lots, where players get weapons, are left as they are.

mods.py applies it to the gameparam on top of every other layer.
"""
from ng7_hammer import weapon as hammer     # also puts scripts/ and scripts/sojin on sys.path
from bbparam import Param, load_paramdefs
from fromsoft import dcx_compress

DAMAGE = ('attackBasePhysics', 'attackBaseMagic', 'attackBaseFire', 'attackBaseThunder')
# equip_Wep_Body_GenId is not a weapon: its gem rows all name the attackless row 1000.
HANDS = ('equip_Wep_Right_GenId', 'equip_Subwep_Right_GenId', 'equip_Wep_Left_GenId', 'equip_Subwep_Left_GenId')
PARAMS = (('EquipParamWeapon.param', 'EQUIP_PARAM_WEAPON_ST'), ('WeaponGenParam.param', 'WEAPON_GEN_PARAM_ST'),
          ('CharaInitParam.param', 'CHARACTER_INIT_PARAM'))
FACTOR = 2
BARE_FISTS = range(1_000_000, 1_100_000)    # the family: all its rows
# A copy's id: the original's plus this (again while that is taken), so its last four digits, where
# the upgrade level is, stay. Ids from LIMIT up are other item categories.
OFFSET, LIMIT = 100_000_000, 0x10000000
U16_MAX = 0xFFFF
GAMEPARAM = hammer.GAMEPARAM
set_game = hammer.set_game


class Ng7WeaponsError(ValueError):
    pass


def _params(gp):
    defs = load_paramdefs()
    return [Param(gp.files[gp.index(name)], defs[kind]) for name, kind in PARAMS]


def _attacks(weapons, row):
    return any(weapons.get(row, field) for field in DAMAGE)


def _factor(row):
    return 1 if row in hammer.WEAPON_IDS or row in BARE_FISTS else FACTOR


def _free(row, taken):
    new = row + OFFSET
    while new in taken:
        new += OFFSET
    if new >= LIMIT:
        raise Ng7WeaponsError(f'no free id for a copy of row {row}')
    taken.add(new)
    return new


def _with(param, row, values):
    """A copy of `row`'s bytes with `values` set; the param's own row stays."""
    original = param.rows[row]
    param.rows[row] = bytearray(original)
    for field, value in values.items():
        param.set(row, field, value)
    changed, param.rows[row] = param.rows[row], original
    return changed


def transform(param_raw):
    """`param_raw` (a gameparam.parambnd.dcx) with the players' weapons doubled and the hunter NPCs'
    left at the attack they had."""
    gp = hammer.thunderwright._open(param_raw)
    weapons, gems, hunters = _params(gp)
    doubled = [row for row in weapons.rows if _factor(row) != 1 and _attacks(weapons, row)]
    held = {(row, field): hunters.get(row, field) for row in hunters.rows for field in HANDS}
    # Ids hunters name that no row has (the game has some) must stay without one.
    weapon_ids = set(weapons.rows) | {gems.get(gem, 'wepParamId') for gem in gems.rows}
    gem_ids = set(gems.rows) | set(held.values())
    weapon_copies, gem_copies = {}, {}
    wanted = set(doubled)
    for gem in sorted(set(held.values()) & set(gems.rows)):
        source = gems.get(gem, 'wepParamId')
        if source not in wanted:
            continue
        if source not in weapon_copies:
            weapon_copies[source] = _free(source, weapon_ids)
        gem_copies[gem] = _free(gem, gem_ids)
    for source, new in weapon_copies.items():     # before the doubling: the original attack
        weapons.add(new, source)
        weapons.names[new] = weapons.names[source]
    for source, new in gem_copies.items():
        gems.add(new, source)
        gems.names[new] = gems.names[source]
        gems.set(new, 'wepParamId', weapon_copies[gems.get(source, 'wepParamId')])
    for row in doubled:
        for field in DAMAGE:
            value = weapons.get(row, field) * FACTOR
            if value > U16_MAX:
                raise Ng7WeaponsError(f'weapon {row}: {field} {value} does not fit')
            weapons.set(row, field, value)
    for (row, field), gem in held.items():
        if gem in gem_copies:
            hunters.set(row, field, gem_copies[gem])
    for (name, _kind), param in zip(PARAMS, (weapons, gems, hunters)):
        gp.files[gp.index(name)] = param.to_bytes()
    return dcx_compress(gp.to_bytes(), param_raw)


def verify(param_in, param_out):
    """Reads the made gameparam back: every other file is unchanged; weapons changed in their four
    attack fields only, each doubled (the Stormforged hammers and Bare Fists not at all); gem rows are unchanged;
    and every hunter's weapon is, byte for byte, the row it was."""
    before, after = hammer.thunderwright._open(param_in), hammer.thunderwright._open(param_out)
    if before.names != after.names:
        raise Ng7WeaponsError('the files in the gameparam changed')
    for name in before.names:
        if not any(name.endswith(n) for n, _kind in PARAMS) and \
                before.files[before.index(name)] != after.files[after.index(name)]:
            raise Ng7WeaponsError(f'{name} changed')
    (w0, g0, c0), (w, g, c) = _params(before), _params(after)
    for row in w0.rows:
        factor = _factor(row)
        expected = _with(w0, row, {field: w0.get(row, field) * factor for field in DAMAGE})
        if w.rows.get(row) != expected:
            raise Ng7WeaponsError(f'weapon {row} is not its row with its attack times {factor}')
    if any(g.rows.get(row) != old for row, old in g0.rows.items()):
        raise Ng7WeaponsError('original gem rows changed')
    copies = set(w.rows) - set(w0.rows)
    gem_copies = set(g.rows) - set(g0.rows)
    if any(row >= LIMIT for row in copies | gem_copies):
        raise Ng7WeaponsError('a copy has the id of another item category')
    if set(c.rows) != set(c0.rows):
        raise Ng7WeaponsError('the hunters changed')
    used = set()
    for row in c0.rows:
        if c.rows[row] != _with(c0, row, {field: c.get(row, field) for field in HANDS}):
            raise Ng7WeaponsError(f'hunter {row} has changes other than its weapons')
        for field in HANDS:
            was, now = c0.get(row, field), c.get(row, field)
            if was not in g0.rows:
                if now != was or now in g.rows:
                    raise Ng7WeaponsError(f'hunter {row}: {field} no longer names what it did')
                continue
            source = g0.get(was, 'wepParamId')
            if now == was:
                weapon = source
            else:
                if now not in gem_copies:
                    raise Ng7WeaponsError(f'hunter {row}: {field} was moved to another weapon')
                weapon = g.get(now, 'wepParamId')
                if weapon not in copies or _with(g, now, {'wepParamId': source}) != g0.rows[was]:
                    raise Ng7WeaponsError(f'hunter {row}: {field} has other gem slots')
                used |= {now, weapon}
            # w0 holds the input's rows, before any doubling.
            if w.rows.get(weapon) != w0.rows.get(source):
                raise Ng7WeaponsError(f'hunter {row}: {field} does not have its original attack')
    if used != copies | gem_copies:
        raise Ng7WeaponsError('there are rows no hunter uses')


def make(dvdroot, param_raw):
    """The gameparam given with the players' weapons doubled, checked."""
    set_game(dvdroot)
    out = transform(param_raw)
    verify(param_raw, out)
    return out
