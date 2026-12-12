// KinotaWorld — рецепты предметов Акта I.

ServerEvents.recipes(event => {
  event.shaped(Item.of('kubejs:tuning_fork'), [
    'A A',
    ' S ',
    ' C '
  ], {
    A: 'minecraft:amethyst_shard',
    S: 'minecraft:stick',
    C: 'minecraft:copper_ingot'
  })

  event.shapeless(Item.of('kubejs:fabric_shard', 2), [
    'minecraft:amethyst_shard',
    'minecraft:flint'
  ])

  event.shaped(Item.of('kubejs:monolith_core'), [
    ' S ',
    'SOS',
    ' S '
  ], {
    S: 'kubejs:fabric_shard',
    O: 'minecraft:obsidian'
  })

  event.shaped(Item.of('kubejs:silencer'), [
    ' I ',
    'RWR',
    ' I '
  ], {
    I: 'minecraft:iron_ingot',
    R: 'minecraft:redstone',
    W: 'minecraft:white_wool'
  })

  event.shaped(Item.of('kubejs:measurer'), [
    ' G ',
    'RAR',
    ' C '
  ], {
    G: 'minecraft:glass',
    R: 'minecraft:redstone',
    A: 'minecraft:amethyst_shard',
    C: 'minecraft:copper_ingot'
  })

  event.shaped(Item.of('kubejs:fabric_piercer'), [
    'DCD',
    ' S ',
    ' S '
  ], {
    D: 'minecraft:diamond',
    C: 'kubejs:monolith_core',
    S: 'minecraft:stick'
  })
})
