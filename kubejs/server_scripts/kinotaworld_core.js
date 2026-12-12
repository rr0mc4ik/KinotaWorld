// KinotaWorld — ядро системы Шума и Глобального Натяжения.
// Хранится в server.persistentData (NBT), переживает перезапуски.

const KTW_SCAN_INTERVAL = 200
const KTW_SCAN_RADIUS = 10
const KTW_TENSION_EVERY = 6
const KTW_QUARANTINE_MINUTES = 11
const KTW_BORDER_START_SIZE = 10000
const KTW_BORDER_MIN_SIZE = 500
const KTW_BORDER_SHRINK_TICKS = 2400
const KTW_BORDER_SHRINK_SCANS = Math.ceil(KTW_BORDER_SHRINK_TICKS / KTW_SCAN_INTERVAL)
const KTW_SOURCE_MULT = 2

const KTW_BLOCK_POS = Java.loadClass('net.minecraft.core.BlockPos')

const KTW_SOURCE_RULES = [
  { prefix: 'create:', any: ['mechanical_press', 'mechanical_mixer', 'millstone', 'crushing_wheel', 'mechanical_saw', 'deployer', 'encased_fan', 'blaze_burner', 'steam_engine', 'mechanical_drill', 'mechanical_harvester', 'mechanical_plough', 'mechanical_roller', 'mechanical_crafter', 'water_wheel', 'windmill_bearing', 'flywheel', 'portable_engine', 'mechanical_arm'], w: 1 },
  { prefix: 'mekanism:', any: ['generator', 'reactor', 'miner', 'chamber', 'infuser', 'separator', 'crusher', 'compressor', 'smelter', 'energized', 'boiler', 'laser', 'teleporter'], w: 2 },
  { prefix: 'mekanismgenerators:', any: ['generator', 'reactor', 'turbine'], w: 3 },
  { prefix: 'ae2:', any: ['controller', 'spatial_pylon', 'quantum_ring', 'energy_acceptor', 'pattern_provider'], w: 2 },
  { prefix: 'immersiveengineering:', any: ['metal_press', 'crusher', 'arc_furnace', 'excavator', 'diesel_generator', 'blast_furnace', 'blastfurnace', 'squeezer', 'fermenter', 'mixer', 'refinery', 'assembler'], w: 2 },
  { prefix: 'pneumaticcraft:', any: ['compressor', 'refinery', 'assembly'], w: 2 },
  { prefix: 'botania:', any: ['runic_altar', 'terra_plate', 'alfheim_portal', 'gaia_pylon', 'mana_spreader', 'mana_pool'], w: 1 },
  { prefix: 'spectrum:', any: ['pedestal', 'fusion_shrine', 'spirit_instiller', 'crystallarieum', 'enchanter'], w: 2 },
  { prefix: 'hexcasting:', any: ['altar'], w: 2 },
  { prefix: 'astralsorcery:', any: ['altar', 'ritual_link', 'refraction_table'], w: 2 },
  { prefix: 'occultism:', any: ['sacrific', 'ritual', 'altar'], w: 2 },
  { prefix: 'computercraft:', any: ['computer'], w: 1 },
  { prefix: 'thermal:', any: ['machine', 'dynamo', 'furnace'], w: 2 },
  { prefix: 'draconicevolution:', any: ['generator', 'reactor', 'core'], w: 3 },
  { prefix: 'nuclearcraft:', any: ['reactor', 'fission', 'fusion', 'accelerator'], w: 4 },
  { prefix: 'integrateddynamics:', any: ['part', 'proxy'], w: 1 },
  { prefix: 'rftools', any: ['machine', 'generator'], w: 2 },
  { prefix: 'enderio:', any: ['machine', 'alloy', 'sag_mill', 'smelter', 'furnace', 'generator', 'conduit', 'capacitor'], w: 2 },
  { prefix: 'ars_nouveau:', any: ['imbuement', 'enchanting', 'ritual', 'portal', 'altar'], w: 2 },
  { prefix: 'malum:', any: ['altar', 'ritual', 'spirit'], w: 2 },
  { prefix: 'projecte:', any: ['transmutation', 'condenser'], w: 3 }
]

const KTW_DEFAULTS = {
  ktw_tension: 0,
  ktw_noise: 0,
  ktw_act: 1,
  ktw_flags: 0,
  ktw_q_active: 0,
  ktw_border_active: 0,
  ktw_border_size: KTW_BORDER_START_SIZE,
  ktw_border_msgs: 0,
  ktw_scan_counter: 0
}

function ktwInit(server) {
  const d = server.persistentData
  for (const key in KTW_DEFAULTS) {
    if (!d.contains(key)) d.putInt(key, KTW_DEFAULTS[key])
  }
  if (!d.contains('ktw_q_end')) d.putLong('ktw_q_end', 0)
  if (!d.contains('ktw_q_start')) d.putLong('ktw_q_start', 0)
  if (!d.contains('ktw_border_next')) d.putLong('ktw_border_next', 0)
}

function ktwClamp(value) {
  let v = Math.round(Number(value))
  if (isNaN(v)) v = 0
  return Math.max(0, Math.min(100, v))
}

function ktwClock(server) {
  return server.persistentData.getInt('ktw_scan_counter')
}

function ktwPlayers(server) {
  const list = server.players
  const out = []
  for (let i = 0; i < list.size(); i++) out.push(list.get(i))
  return out
}

function ktwBar(value) {
  const filled = Math.round(value / 5)
  let s = ''
  for (let i = 0; i < 20; i++) s += (i < filled ? '█' : '░')
  return s
}

function ktwNoiseColor(value) {
  if (value >= 100) return '§4'
  if (value >= 75) return '§c'
  if (value >= 50) return '§6'
  if (value >= 30) return '§e'
  return '§a'
}

function ktwQuarantineLeft(server) {
  const d = server.persistentData
  if (d.getInt('ktw_q_active') !== 1) return 0
  const left = d.getLong('ktw_q_end') - ktwClock(server)
  return Math.max(0, Math.ceil(left / 6))
}

function ktwStatusText(server) {
  ktwInit(server)
  const d = server.persistentData
  const q = d.getInt('ktw_q_active') === 1 ? (ktwQuarantineLeft(server) + ' мин') : 'нет'
  return '§6Натяжение: §f' + d.getInt('ktw_tension') + '%§7 · §eШум: §f' + d.getInt('ktw_noise') +
         '%§7 · §aАкт: §f' + d.getInt('ktw_act') + '§7 · §cКарантин: §f' + q +
         '§7 · §8Граница: §f' + d.getInt('ktw_border_size')
}

function ktwReply(ctx, text) {
  const player = ctx.source.player
  if (player) {
    player.tell(text)
  } else {
    ctx.source.server.tell(text)
  }
  return 1
}

function ktwBroadcast(server, text) {
  server.tell(text)
}

function ktwSound(player, id, volume, pitch) {
  player.runCommandSilent('playsound ' + id + ' master @s ~ ~ ~ ' + volume + ' ' + pitch)
}

function ktwSoundAll(server, id, volume, pitch) {
  const players = ktwPlayers(server)
  for (let i = 0; i < players.length; i++) ktwSound(players[i], id, volume, pitch)
}

function ktwJsonText(text) {
  return JSON.stringify({ text: text }).replace(/ /g, '\\u0020')
}

function ktwTitleAll(server, title, subtitle) {
  server.runCommandSilent('title @a times 10 60 20')
  if (subtitle) server.runCommandSilent('title @a subtitle ' + ktwJsonText(subtitle))
  server.runCommandSilent('title @a title ' + ktwJsonText(title))
}

function ktwActionbar(player, text) {
  player.runCommandSilent('title @s actionbar ' + ktwJsonText(text))
}

function ktwChunkKey(level, cx, cz) {
  return level.dimension.toString() + '|' + cx + ',' + cz
}

function ktwPlayerChunkKey(player) {
  const cx = Math.floor(player.getX() / 16)
  const cz = Math.floor(player.getZ() / 16)
  return ktwChunkKey(player.level, cx, cz)
}

function ktwSourceWeight(id) {
  if (id.indexOf('minecraft:') === 0) {
    if (id === 'minecraft:amethyst_cluster' || id === 'minecraft:budding_amethyst' || id === 'minecraft:amethyst_block') return 1
    return 0
  }
  for (let i = 0; i < KTW_SOURCE_RULES.length; i++) {
    const rule = KTW_SOURCE_RULES[i]
    if (id.indexOf(rule.prefix) !== 0) continue
    for (let j = 0; j < rule.any.length; j++) {
      if (id.indexOf(rule.any[j]) >= 0) return rule.w
    }
  }
  return 0
}

function ktwScanSources(level, x, y, z) {
  const minY = level.getMinBuildHeight()
  const maxY = level.getMaxBuildHeight() - 1
  const r = KTW_SCAN_RADIUS
  let total = 0
  for (let dx = -r; dx <= r; dx++) {
    const bx = x + dx
    for (let dz = -r; dz <= r; dz++) {
      const bz = z + dz
      for (let dy = -r; dy <= r; dy++) {
        const by = y + dy
        if (by < minY || by > maxY) continue
        const weight = ktwSourceWeight(level.getBlockState(new KTW_BLOCK_POS(bx, by, bz)).id)
        if (weight > 0) {
          total += weight
          if (total >= 60) return total
        }
      }
    }
  }
  return total
}

function ktwAmethystNear(level, x, y, z, radius) {
  const minY = level.getMinBuildHeight()
  const maxY = level.getMaxBuildHeight() - 1
  for (let dx = -radius; dx <= radius; dx++) {
    for (let dz = -radius; dz <= radius; dz++) {
      for (let dy = -radius; dy <= radius; dy++) {
        const by = y + dy
        if (by < minY || by > maxY) continue
        const id = level.getBlockState(new KTW_BLOCK_POS(x + dx, by, z + dz)).id
        if (id.indexOf('amethyst') >= 0) return true
      }
    }
  }
  return false
}

function ktwBand(value) {
  if (value >= 100) return 4
  if (value >= 75) return 3
  if (value >= 50) return 2
  if (value >= 30) return 1
  return 0
}

function ktwNoiseBand(player, score) {
  const pd = player.persistentData
  const prev = pd.getInt('ktw_band')
  const band = ktwBand(score)
  if (band > prev) {
    pd.putInt('ktw_band', band)
    if (band >= 2) {
      const msg = band === 4 ? '§4Шум предельный — слой нестабилен' : (band === 3 ? '§cШум критический' : '§eШум растёт')
      ktwActionbar(player, msg)
      ktwSound(player, 'minecraft:block.amethyst_block.resonate', 0.5, Math.max(0.6, 1.2 - band * 0.15))
    }
  } else if (band < prev) {
    pd.putInt('ktw_band', band)
  }
}

function ktwGlobalDecay(server) {
  const d = server.persistentData
  const chunks = d.getCompound('ktw_chunks')
  const keys = chunks.getAllKeys().toArray()
  for (let i = 0; i < keys.length; i++) {
    const key = String(keys[i])
    const v = chunks.getInt(key) - 1
    if (v <= 0) chunks.remove(key)
    else chunks.putInt(key, v)
  }
  d.put('ktw_chunks', chunks)
}

function ktwScanChunks(server) {
  const d = server.persistentData
  const chunks = d.getCompound('ktw_chunks')
  const players = ktwPlayers(server)
  let maxNoise = 0
  for (let i = 0; i < players.length; i++) {
    const player = players[i]
    const level = player.level
    const x = Math.floor(player.getX())
    const y = Math.floor(player.getY())
    const z = Math.floor(player.getZ())
    const cx = Math.floor(x / 16)
    const cz = Math.floor(z / 16)
    const key = ktwChunkKey(level, cx, cz)
    const sources = ktwScanSources(level, x, y, z)
    let target = Math.min(100, Math.round(sources * KTW_SOURCE_MULT))
    if (d.getInt('ktw_q_active') === 1 && target > 0) target = Math.min(100, target + 30)
    let score = chunks.getInt(key)
    if (score < target) score = Math.min(target, score + 2)
    else if (score > target) score = Math.max(target, score - 1)
    chunks.putInt(key, score)
    for (let ox = -1; ox <= 1; ox++) {
      for (let oz = -1; oz <= 1; oz++) {
        const near = chunks.getInt(ktwChunkKey(level, cx + ox, cz + oz))
        if (near > maxNoise) maxNoise = near
      }
    }
    ktwNoiseBand(player, score)
  }
  d.put('ktw_chunks', chunks)
  d.putInt('ktw_noise', maxNoise)
  return maxNoise
}

function ktwFlag(server, bit) {
  const d = server.persistentData
  const flags = d.getInt('ktw_flags')
  if ((flags & bit) !== 0) return false
  d.putInt('ktw_flags', flags | bit)
  return true
}

function ktwRaiseAct(server, act) {
  const d = server.persistentData
  if (d.getInt('ktw_act') >= act) return false
  d.putInt('ktw_act', act)
  return true
}

function ktwCheckThresholds(server) {
  const d = server.persistentData
  const t = d.getInt('ktw_tension')

  if (t >= 25 && ktwFlag(server, 1)) {
    ktwBroadcast(server, '§5Мембрана дрогнула. Мир отметил ваш Шум.')
    ktwSoundAll(server, 'minecraft:block.amethyst_block.resonate', 0.7, 0.8)
  }
  if (t >= 35 && ktwFlag(server, 2)) {
    const raised = ktwRaiseAct(server, 2)
    ktwBroadcast(server, '§eНатяжение пересекло 35%. ' + (raised ? 'Начался §lАкт II — Резонанс§r§e.' : 'Резонанс усиливается.'))
    if (raised) {
      ktwTitleAll(server, '§eАКТ II — РЕЗОНАНС', '§7Монолиты отзываются на ваш Шум')
      ktwSoundAll(server, 'minecraft:entity.enderman.stare', 0.6, 0.7)
    }
  }
  if (t >= 50 && ktwFlag(server, 4)) {
    ktwBroadcast(server, '§6Шум поднялся выше половины. Тени под потолком шевелятся.')
    const players = ktwPlayers(server)
    for (let i = 0; i < players.length; i++) {
      players[i].runCommandSilent('particle minecraft:squid_ink ~ ~1 ~ 2 2 2 0 20 force')
    }
  }
  if (t >= 60 && ktwFlag(server, 8)) {
    ktwBroadcast(server, '§cВ слое появились трещины. Аномалии просачиваются.')
    ktwSoundAll(server, 'minecraft:block.sculk_sensor.clicking', 0.8, 0.6)
  }
  if (t >= 70 && ktwFlag(server, 16)) {
    const raised = ktwRaiseAct(server, 3)
    ktwBroadcast(server, '§cНатяжение 70%. ' + (raised ? 'Начался §lАкт III — Схлопывание§r§c. ' : '') + 'Граница мира сжимается.')
    ktwBorderStart(server)
    if (raised) {
      ktwTitleAll(server, '§cАКТ III — СХЛОПЫВАНИЕ', '§7Мембрана больше не держит')
      ktwSoundAll(server, 'minecraft:entity.wither.spawn', 0.4, 0.5)
    }
  }
  if (t >= 75 && ktwFlag(server, 32)) {
    ktwBroadcast(server, '§dПробойник Ткани теперь вскрывает разломы при Шуме ≥ 75%.')
  }
  if (t >= 85 && ktwFlag(server, 64)) {
    ktwBroadcast(server, '§4Натяжение 85%. Запущена обработка Карантина.')
    ktwQuarantineStart(server, KTW_QUARANTINE_MINUTES, false)
  }
  if (t >= 90 && ktwFlag(server, 128)) {
    ktwBroadcast(server, '§4Слой на грани схлопывания. Карантин может не удержать.')
    ktwSoundAll(server, 'minecraft:block.respawn_anchor.deplete', 0.9, 0.5)
  }
  if (t >= 100 && ktwFlag(server, 256)) {
    ktwBroadcast(server, '§4Предел. Ткань рвётся. Карантин неизбежен.')
    const players = ktwPlayers(server)
    for (let i = 0; i < players.length; i++) {
      players[i].runCommandSilent('effect give @s minecraft:blindness 6 0 true')
      players[i].runCommandSilent('effect give @s minecraft:darkness 8 0 true')
      ktwSound(players[i], 'minecraft:entity.wither.death', 1.0, 0.6)
    }
    ktwQuarantineStart(server, KTW_QUARANTINE_MINUTES, true)
  }
}

function ktwUpdateTension(server, maxNoise) {
  const d = server.persistentData
  let delta = 0
  if (maxNoise >= 75) delta = 3
  else if (maxNoise >= 50) delta = 2
  else if (maxNoise >= 30) delta = 1
  else if (maxNoise < 10) delta = -1
  if (d.getInt('ktw_q_active') === 1) delta += 1
  d.putInt('ktw_tension', ktwClamp(d.getInt('ktw_tension') + delta))
  ktwCheckThresholds(server)
}

function ktwQuarantineStart(server, minutes, silent) {
  const d = server.persistentData
  if (d.getInt('ktw_q_active') === 1) return false
  let mins = Math.round(Number(minutes))
  if (isNaN(mins) || mins < 1) mins = KTW_QUARANTINE_MINUTES
  mins = Math.min(60, mins)
  const now = ktwClock(server)
  d.putInt('ktw_q_active', 1)
  d.putLong('ktw_q_start', now)
  d.putLong('ktw_q_end', now + mins * 6)
  if (!silent) {
    ktwBroadcast(server, '§4[Карантин] Слой начал обработку. Продержитесь ' + mins + ' мин.')
    ktwTitleAll(server, '§cКАРАНТИН', '§7Стабилизируйте Шум в своих чанках')
    ktwSoundAll(server, 'minecraft:block.beacon.activate', 0.8, 0.6)
  }
  return true
}

function ktwQuarantineFinish(server, silent) {
  const d = server.persistentData
  if (d.getInt('ktw_q_active') !== 1) return false
  d.putInt('ktw_q_active', 0)
  d.putLong('ktw_q_end', 0)
  d.putInt('ktw_tension', ktwClamp(d.getInt('ktw_tension') - 15))
  const chunks = d.getCompound('ktw_chunks')
  const keys = chunks.getAllKeys().toArray()
  for (let i = 0; i < keys.length; i++) {
    const key = String(keys[i])
    const v = Math.floor(chunks.getInt(key) * 0.5)
    if (v <= 0) chunks.remove(key)
    else chunks.putInt(key, v)
  }
  d.put('ktw_chunks', chunks)
  if (!silent) {
    ktwBroadcast(server, '§a[Карантин] Обработка завершена. Натяжение спало, Шум рассеян.')
    ktwTitleAll(server, '§aКАРАНТИН ЗАВЕРШЁН', '§7Слой стабилизирован')
    ktwSoundAll(server, 'minecraft:block.beacon.deactivate', 0.8, 1.0)
  }
  return true
}

function ktwLeak(server, players) {
  if (players.length === 0) return
  const player = players[Math.floor(Math.random() * players.length)]
  player.runCommandSilent('execute at @s run summon minecraft:vex ~ ~12 ~ {Tags:["ktw_leak"]}')
  ktwSound(player, 'minecraft:entity.vex.ambient', 1.0, 0.5)
  ktwActionbar(player, '§4Ткань не выдержала — аномалия прорвалась рядом!')
}

function ktwQuarantineTick(server, maxNoise, counter) {
  const d = server.persistentData
  if (d.getInt('ktw_q_active') !== 1) return
  if (ktwClock(server) >= d.getLong('ktw_q_end')) {
    ktwQuarantineFinish(server, false)
    return
  }
  if (counter % KTW_TENSION_EVERY !== 0) return
  const players = ktwPlayers(server)
  for (let i = 0; i < players.length; i++) {
    const player = players[i]
    if (maxNoise >= 50) {
      player.runCommandSilent('effect give @s minecraft:nausea 8 0 true')
    }
    if (maxNoise >= 75) {
      player.runCommandSilent('effect give @s minecraft:darkness 5 0 true')
      player.runCommandSilent('effect give @s minecraft:mining_fatigue 8 0 true')
      player.runCommandSilent('particle minecraft:squid_ink ~ ~1 ~ 2 2 2 0 20 force')
    }
  }
  if (maxNoise >= 85 && Math.random() < 0.2) ktwLeak(server, players)
}

function ktwBorderAnnounce(server, size) {
  const d = server.persistentData
  const marks = [7500, 5000, 2500, 1000]
  const flags = d.getInt('ktw_border_msgs')
  for (let i = 0; i < marks.length; i++) {
    if (size === marks[i] && (flags & (1 << i)) === 0) {
      d.putInt('ktw_border_msgs', flags | (1 << i))
      ktwBroadcast(server, '§c[Мембрана] До границы осталось ' + size + ' блоков.')
      ktwSoundAll(server, 'minecraft:block.note_block.bass', 0.7, 0.5)
    }
  }
}

function ktwBorderStart(server) {
  const d = server.persistentData
  if (d.getInt('ktw_border_active') === 1) return false
  let size = d.getInt('ktw_border_size')
  if (size <= 0 || size > KTW_BORDER_START_SIZE) size = KTW_BORDER_START_SIZE
  d.putInt('ktw_border_size', size)
  d.putLong('ktw_border_next', ktwClock(server) + KTW_BORDER_SHRINK_SCANS)
  d.putInt('ktw_border_active', 1)
  server.runCommandSilent('worldborder damage amount 0.4')
  server.runCommandSilent('worldborder damage buffer 5')
  server.runCommandSilent('worldborder warning distance 10')
  server.runCommandSilent('worldborder set ' + size)
  ktwBroadcast(server, '§c[Мембрана] Граница мира: ' + size + ' блоков и сжимается.')
  ktwSoundAll(server, 'minecraft:block.respawn_anchor.deplete', 0.8, 0.7)
  return true
}

function ktwUpdateBorder(server) {
  const d = server.persistentData
  if (d.getInt('ktw_border_active') !== 1) return
  const now = ktwClock(server)
  if (now < d.getLong('ktw_border_next')) return
  let size = d.getInt('ktw_border_size') - 1
  if (size <= KTW_BORDER_MIN_SIZE) {
    size = KTW_BORDER_MIN_SIZE
    d.putInt('ktw_border_size', size)
    d.putInt('ktw_border_active', 0)
    server.runCommandSilent('worldborder set ' + size)
    ktwBroadcast(server, '§a[Мембрана] Сжатие остановлено на минимуме (' + size + ' блоков).')
    return
  }
  d.putInt('ktw_border_size', size)
  d.putLong('ktw_border_next', now + KTW_BORDER_SHRINK_SCANS)
  server.runCommandSilent('worldborder set ' + size)
  ktwBorderAnnounce(server, size)
}

function ktwChunkReport(server, player) {
  const d = server.persistentData
  const level = player.level
  const x = Math.floor(player.getX())
  const y = Math.floor(player.getY())
  const z = Math.floor(player.getZ())
  const cx = Math.floor(x / 16)
  const cz = Math.floor(z / 16)
  const key = ktwChunkKey(level, cx, cz)
  const chunks = d.getCompound('ktw_chunks')
  const score = chunks.getInt(key)
  let near = score
  for (let ox = -1; ox <= 1; ox++) {
    for (let oz = -1; oz <= 1; oz++) {
      const v = chunks.getInt(ktwChunkKey(level, cx + ox, cz + oz))
      if (v > near) near = v
    }
  }
  const sources = ktwScanSources(level, x, y, z)
  const q = d.getInt('ktw_q_active') === 1 ? ('активен, ' + ktwQuarantineLeft(server) + ' мин') : 'нет'
  const border = d.getInt('ktw_border_active') === 1 ? (d.getInt('ktw_border_size') + ' блоков, сжимается') : (d.getInt('ktw_border_size') + ' блоков')
  return '§6=== Показания Измерителя ===\n' +
    '§7Чанк: §f' + cx + ', ' + cz + ' §8(' + level.dimension + ')\n' +
    '§7Шум чанка: ' + ktwNoiseColor(score) + ktwBar(score) + ' §f' + score + '%\n' +
    '§7Шум рядом: ' + ktwNoiseColor(near) + near + '%\n' +
    '§7Источники: §f' + sources + ' §7ед.\n' +
    '§7Натяжение: §f' + d.getInt('ktw_tension') + '% §7· §aАкт §f' + d.getInt('ktw_act') + '\n' +
    '§7Карантин: §f' + q + '\n' +
    '§7Граница: §f' + border
}

function ktwShortReport(server, player) {
  const d = server.persistentData
  const chunks = d.getCompound('ktw_chunks')
  const score = chunks.getInt(ktwPlayerChunkKey(player))
  return '§6Шум: ' + ktwNoiseColor(score) + score + '%§7 · §6Натяжение: §f' + d.getInt('ktw_tension') +
         '%§7 · §aАкт: §f' + d.getInt('ktw_act')
}

function ktwCooldownLeft(server, player, tag, seconds) {
  const pd = player.persistentData
  const key = 'ktw_cd_' + tag
  const now = ktwClock(server)
  const has = pd.contains(key)
  const last = pd.getLong(key)
  const step = Math.max(1, Math.round(KTW_SCAN_INTERVAL / 20))
  const wait = Math.max(0, Math.round(seconds / step))
  const elapsed = now - last
  if (has && elapsed < wait) return Math.ceil((wait - elapsed) * step)
  pd.putLong(key, now)
  return 0
}

function ktwAbsorbChunk(server, player, delta) {
  const d = server.persistentData
  const chunks = d.getCompound('ktw_chunks')
  const key = ktwPlayerChunkKey(player)
  const before = chunks.getInt(key)
  const after = Math.max(0, Math.min(100, before + delta))
  chunks.putInt(key, after)
  d.put('ktw_chunks', chunks)
  return { before: before, after: after }
}

ServerEvents.loaded(event => {
  const server = event.server
  ktwInit(server)
  const d = server.persistentData
  if (d.getInt('ktw_border_active') === 1) {
    let next = d.getLong('ktw_border_next')
    if (next <= 0) {
      next = ktwClock(server) + KTW_BORDER_SHRINK_SCANS
      d.putLong('ktw_border_next', next)
    }
    server.runCommandSilent('worldborder damage amount 0.4')
    server.runCommandSilent('worldborder damage buffer 5')
    server.runCommandSilent('worldborder warning distance 10')
    server.runCommandSilent('worldborder set ' + d.getInt('ktw_border_size'))
  }
  if (d.getInt('ktw_q_active') === 1 && ktwClock(server) >= d.getLong('ktw_q_end')) {
    ktwQuarantineFinish(server, true)
  }
  console.info('[KinotaWorld] Ядро загружено. ' + ktwStatusText(server))
})

ServerEvents.tick(event => {
  const server = event.server
  if (server.getTickCount() % KTW_SCAN_INTERVAL !== 0) return
  ktwInit(server)
  const d = server.persistentData
  const maxNoise = ktwScanChunks(server)
  const counter = d.getInt('ktw_scan_counter') + 1
  d.putInt('ktw_scan_counter', counter)
  if (counter % KTW_TENSION_EVERY === 0) ktwGlobalDecay(server)
  ktwQuarantineTick(server, maxNoise, counter)
  ktwUpdateBorder(server)
  if (counter % KTW_TENSION_EVERY === 0) ktwUpdateTension(server, maxNoise)
})

ItemEvents.rightClicked('kubejs:tuning_fork', event => {
  const player = event.player
  const server = player.level.getServer()
  if (!server) return
  player.tell(ktwShortReport(server, player))
  const level = player.level
  const x = Math.floor(player.getX())
  const y = Math.floor(player.getY())
  const z = Math.floor(player.getZ())
  if (!ktwAmethystNear(level, x, y, z, 5)) return
  const cd = ktwCooldownLeft(server, player, 'fork_shard', 300)
  if (cd > 0) {
    ktwActionbar(player, '§7Аметист ещё не отозвался: §f' + cd + ' с')
    return
  }
  player.give(Item.of('kubejs:fabric_shard'))
  player.tell('§dКамертон поймал резонанс аметиста — выпал §fОсколок Ткани§d.')
  ktwSound(player, 'minecraft:block.amethyst_cluster.break', 0.9, 1.2)
})

ItemEvents.rightClicked('kubejs:measurer', event => {
  const player = event.player
  const server = player.level.getServer()
  if (!server) return
  player.tell(ktwChunkReport(server, player))
  ktwSound(player, 'minecraft:block.amethyst_block.chime', 0.6, 1.4)
})

ItemEvents.rightClicked('kubejs:silencer', event => {
  const player = event.player
  const server = player.level.getServer()
  if (!server) return
  const cd = ktwCooldownLeft(server, player, 'silencer', 90)
  if (cd > 0) {
    ktwActionbar(player, '§7Глушитель остывает: §f' + cd + ' с')
    return
  }
  const res = ktwAbsorbChunk(server, player, -25)
  ktwSound(player, 'minecraft:block.wool.place', 1.0, 0.5)
  player.runCommandSilent('particle minecraft:cloud ~ ~1 ~ 1 1 1 0.01 25 force')
  player.tell('§7Глушитель погасил колебания: §f' + res.before + '% → ' + res.after + '%')
})

ItemEvents.rightClicked('kubejs:monolith_core', event => {
  const player = event.player
  const server = player.level.getServer()
  if (!server) return
  if (event.item.getCount() <= 0) return
  const res = ktwAbsorbChunk(server, player, -60)
  const d = server.persistentData
  d.putInt('ktw_tension', ktwClamp(d.getInt('ktw_tension') - 5))
  event.item.shrink(1)
  ktwSound(player, 'minecraft:block.beacon.deactivate', 1.0, 0.5)
  player.runCommandSilent('particle minecraft:end_rod ~ ~1 ~ 1 1 1 0.05 40 force')
  player.tell('§bЯдро Монолита поглотило Шум: §f' + res.before + '% → ' + res.after + '%§b, Натяжение −5%.')
})

ItemEvents.rightClicked('kubejs:fabric_piercer', event => {
  const player = event.player
  const server = player.level.getServer()
  if (!server) return
  const d = server.persistentData
  const chunks = d.getCompound('ktw_chunks')
  const score = chunks.getInt(ktwPlayerChunkKey(player))
  if (score < 75) {
    player.tell('§7Пробойник бесполезен: Шум чанка §f' + score + '%§7 (нужно ≥ 75%).')
    return
  }
  const cd = ktwCooldownLeft(server, player, 'piercer', 180)
  if (cd > 0) {
    ktwActionbar(player, '§7Ткань ещё затягивается: §f' + cd + ' с')
    return
  }
  const res = ktwAbsorbChunk(server, player, -30)
  const shards = 1 + Math.floor(Math.random() * 2)
  player.give(Item.of('kubejs:fabric_shard', shards))
  if (Math.random() < 0.15) player.give(Item.of('kubejs:monolith_core'))
  player.runCommandSilent('effect give @s minecraft:darkness 6 0 true')
  player.runCommandSilent('effect give @s minecraft:nausea 4 0 true')
  ktwSound(player, 'minecraft:entity.enderman.teleport', 1.0, 0.6)
  player.runCommandSilent('particle minecraft:reverse_portal ~ ~1 ~ 2 2 2 0.2 60 force')
  player.tell('§dТкань вскрыта: §f' + res.before + '% → ' + res.after + '%§d. Осколков: §f' + shards)
})

ServerEvents.commandRegistry(event => {
  const { commands: Commands, arguments: Arguments } = event

  const status = ctx => ktwReply(ctx, ktwStatusText(ctx.source.server))

  const intArg = name => Commands.argument(name, Arguments.INTEGER.create(event))

  const mutate = (ctx, key, mode, argName) => {
    const server = ctx.source.server
    const d = server.persistentData
    ktwInit(server)
    const input = Math.round(Number(Arguments.INTEGER.getResult(ctx, argName)))
    const value = (mode === 'set') ? ktwClamp(input) : ktwClamp(d.getInt(key) + input)
    d.putInt(key, value)
    if (key === 'ktw_noise' && ctx.source.player) {
      const chunks = d.getCompound('ktw_chunks')
      chunks.putInt(ktwPlayerChunkKey(ctx.source.player), value)
      d.put('ktw_chunks', chunks)
    }
    if (key === 'ktw_tension') ktwCheckThresholds(server)
    return ktwReply(ctx, ktwStatusText(server))
  }

  const setAct = ctx => {
    const server = ctx.source.server
    let v = Math.round(Number(Arguments.INTEGER.getResult(ctx, 'act')))
    if (isNaN(v)) v = 1
    v = Math.max(1, Math.min(3, v))
    server.persistentData.putInt('ktw_act', v)
    return ktwReply(ctx, ktwStatusText(server))
  }

  const chunkStatus = ctx => {
    const player = ctx.source.player
    if (!player) return ktwReply(ctx, '§cКоманда доступна только игроку.')
    return ktwReply(ctx, ktwChunkReport(ctx.source.server, player))
  }

  const scanNow = ctx => {
    const server = ctx.source.server
    const maxNoise = ktwScanChunks(server)
    return ktwReply(ctx, '§eСкан завершён. §7Максимальный Шум рядом: §f' + maxNoise + '%')
  }

  const qstatus = ctx => {
    const server = ctx.source.server
    const d = server.persistentData
    ktwInit(server)
    const text = d.getInt('ktw_q_active') === 1 ? ('§cКарантин: §fактивен, осталось ' + ktwQuarantineLeft(server) + ' мин') : '§7Карантин не активен'
    return ktwReply(ctx, text + '§7 · §cГраница: §f' + d.getInt('ktw_border_size'))
  }

  const qstartDefault = ctx => {
    const ok = ktwQuarantineStart(ctx.source.server, KTW_QUARANTINE_MINUTES, false)
    return ktwReply(ctx, ok ? '§c[Карантин] Запущен на ' + KTW_QUARANTINE_MINUTES + ' мин.' : '§7Карантин уже активен.')
  }

  const qstartMin = ctx => {
    const m = Math.round(Number(Arguments.INTEGER.getResult(ctx, 'minutes')))
    const ok = ktwQuarantineStart(ctx.source.server, m, false)
    return ktwReply(ctx, ok ? ('§c[Карантин] Запущен на ' + m + ' мин.') : '§7Карантин уже активен.')
  }

  const qstop = ctx => {
    const ok = ktwQuarantineFinish(ctx.source.server, false)
    return ktwReply(ctx, ok ? '§a[Карантин] Остановлен вручную.' : '§7Карантин не активен.')
  }

  const bstatus = ctx => {
    const server = ctx.source.server
    const d = server.persistentData
    ktwInit(server)
    const text = d.getInt('ktw_border_active') === 1 ? '§cсжимается' : '§7стабильна'
    return ktwReply(ctx, '§cГраница: §f' + d.getInt('ktw_border_size') + ' блоков§7, ' + text)
  }

  const bstart = ctx => {
    const ok = ktwBorderStart(ctx.source.server)
    return ktwReply(ctx, ok ? '§c[Мембрана] Сжатие границы запущено.' : '§7Граница уже сжимается.')
  }

  const bstop = ctx => {
    const server = ctx.source.server
    const d = server.persistentData
    if (d.getInt('ktw_border_active') !== 1) return ktwReply(ctx, '§7Граница не сжимается.')
    d.putInt('ktw_border_active', 0)
    return ktwReply(ctx, '§a[Мембрана] Сжатие границы остановлено на ' + d.getInt('ktw_border_size') + ' блоках.')
  }

  const bset = ctx => {
    const server = ctx.source.server
    const d = server.persistentData
    let size = Math.round(Number(Arguments.INTEGER.getResult(ctx, 'size')))
    if (isNaN(size)) size = KTW_BORDER_START_SIZE
    size = Math.max(KTW_BORDER_MIN_SIZE, Math.min(KTW_BORDER_START_SIZE, size))
    d.putInt('ktw_border_size', size)
    server.runCommandSilent('worldborder set ' + size)
    return ktwReply(ctx, '§e[Мембрана] Граница выставлена: ' + size + ' блоков.')
  }

  const reset = ctx => {
    const server = ctx.source.server
    const d = server.persistentData
    d.putInt('ktw_tension', 0)
    d.putInt('ktw_noise', 0)
    d.putInt('ktw_act', 1)
    d.putInt('ktw_flags', 0)
    d.putInt('ktw_q_active', 0)
    d.putLong('ktw_q_end', 0)
    d.putLong('ktw_q_start', 0)
    d.putInt('ktw_border_active', 0)
    d.putInt('ktw_border_size', KTW_BORDER_START_SIZE)
    d.putInt('ktw_border_msgs', 0)
    d.putInt('ktw_scan_counter', 0)
    d.remove('ktw_chunks')
    server.runCommandSilent('worldborder set ' + KTW_BORDER_START_SIZE)
    const players = ktwPlayers(server)
    for (let i = 0; i < players.length; i++) {
      const pd = players[i].persistentData
      const pkeys = pd.getAllKeys().toArray()
      for (let j = 0; j < pkeys.length; j++) {
        const k = String(pkeys[j])
        if (k.indexOf('ktw_cd_') === 0) pd.remove(k)
      }
      pd.putInt('ktw_band', 0)
    }
    return ktwReply(ctx, '§aСистема KinotaWorld сброшена. ' + ktwStatusText(server))
  }

  event.register(
    Commands.literal('kinota')
      .executes(status)
      .then(Commands.literal('status').executes(status))
      .then(Commands.literal('tension')
        .executes(status)
        .then(Commands.literal('get').executes(status))
        .then(Commands.literal('set').requires(s => s.hasPermission(2))
          .then(intArg('value').executes(ctx => mutate(ctx, 'ktw_tension', 'set', 'value'))))
        .then(Commands.literal('add').requires(s => s.hasPermission(2))
          .then(intArg('value').executes(ctx => mutate(ctx, 'ktw_tension', 'add', 'value')))))
      .then(Commands.literal('noise')
        .executes(status)
        .then(Commands.literal('get').executes(status))
        .then(Commands.literal('set').requires(s => s.hasPermission(2))
          .then(intArg('value').executes(ctx => mutate(ctx, 'ktw_noise', 'set', 'value'))))
        .then(Commands.literal('add').requires(s => s.hasPermission(2))
          .then(intArg('value').executes(ctx => mutate(ctx, 'ktw_noise', 'add', 'value')))))
      .then(Commands.literal('act').requires(s => s.hasPermission(2))
        .then(intArg('act').executes(setAct)))
      .then(Commands.literal('chunk').executes(chunkStatus))
      .then(Commands.literal('scan').requires(s => s.hasPermission(2))
        .executes(scanNow))
      .then(Commands.literal('quarantine')
        .executes(qstatus)
        .then(Commands.literal('start').requires(s => s.hasPermission(2))
          .executes(qstartDefault)
          .then(intArg('minutes').executes(qstartMin)))
        .then(Commands.literal('stop').requires(s => s.hasPermission(2))
          .executes(qstop)))
      .then(Commands.literal('border')
        .executes(bstatus)
        .then(Commands.literal('start').requires(s => s.hasPermission(2))
          .executes(bstart))
        .then(Commands.literal('stop').requires(s => s.hasPermission(2))
          .executes(bstop))
        .then(Commands.literal('set').requires(s => s.hasPermission(2))
          .then(intArg('size').executes(bset))))
      .then(Commands.literal('reset').requires(s => s.hasPermission(2))
        .executes(reset))
  )
})
