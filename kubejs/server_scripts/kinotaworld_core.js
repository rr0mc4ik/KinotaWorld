// KinotaWorld — ядро системы Шума и Глобального Натяжения.
// Хранится в server.persistentData (NBT), переживает перезапуски.

const KTW_DEFAULTS = { ktw_tension: 0, ktw_noise: 0, ktw_act: 1 }

function ktwInit(server) {
  const d = server.persistentData
  for (const key in KTW_DEFAULTS) {
    if (!d.contains(key)) d.putInt(key, KTW_DEFAULTS[key])
  }
}

function ktwClamp(value) {
  let v = Math.round(Number(value))
  if (isNaN(v)) v = 0
  return Math.max(0, Math.min(100, v))
}

function ktwStatusText(server) {
  ktwInit(server)
  const d = server.persistentData
  return '§6Натяжение: §f' + d.getInt('ktw_tension') + '%§7 · §eШум: §f' + d.getInt('ktw_noise') +
         '%§7 · §aАкт: §f' + d.getInt('ktw_act')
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

ServerEvents.loaded(event => {
  ktwInit(event.server)
  console.info('[KinotaWorld] Ядро загружено. ' + ktwStatusText(event.server))
})

ServerEvents.tick(event => {
  const server = event.server
  if (server.tickCount % 20 !== 0) return
  const d = server.persistentData
  const bar = Text.literal(
    '§6Натяжение §f' + d.getInt('ktw_tension') + '% §8| §eШум §f' + d.getInt('ktw_noise') +
    '% §8| §aАкт ' + d.getInt('ktw_act')
  )
  server.players.forEach(p => p.setStatusMessage(bar))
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

  const reset = ctx => {
    const server = ctx.source.server
    const d = server.persistentData
    d.putInt('ktw_tension', 0)
    d.putInt('ktw_noise', 0)
    d.putInt('ktw_act', 1)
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
      .then(Commands.literal('reset').requires(s => s.hasPermission(2))
        .executes(reset))
  )
})
