// KinotaWorld — регистрация предметов (Акт I).
// Текстуры берём ванильные (плоские спрайты), свои можно подменить позже.

StartupEvents.registry('item', event => {
  event.create('tuning_fork', 'basic')
    .texture('minecraft:item/amethyst_shard')
    .maxStackSize(1)
    .tooltip('§7Резонатор, улавливающий дрожь Мембраны')
    .tooltip('§8Акт I · инструмент наблюдателя')

  event.create('fabric_shard', 'basic')
    .texture('minecraft:item/echo_shard')
    .tooltip('§7Осколок застывшей ткани реальности')
    .tooltip('§8Сырьё для Ядра Монолита')

  event.create('monolith_core', 'basic')
    .texture('minecraft:item/nether_star')
    .glow(true)
    .tooltip('§bЯдро Монолита')
    .tooltip('§7Сгусток плотности, замедляющий схлопывание')

  event.create('silencer', 'basic')
    .texture('minecraft:item/recovery_compass')
    .maxStackSize(1)
    .tooltip('§7Глушитель Шума')
    .tooltip('§8Подавляет локальные колебания')

  event.create('fabric_piercer', 'basic')
    .texture('minecraft:item/trident')
    .maxStackSize(1)
    .glow(true)
    .tooltip('§dПробойник Ткани')
    .tooltip('§7Вскрывает разломы при Шуме ≥ 75%')
})
