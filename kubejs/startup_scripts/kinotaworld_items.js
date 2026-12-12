// KinotaWorld — регистрация предметов (Акт I).
// Текстуры берём ванильные (плоские спрайты), свои можно подменить позже.

StartupEvents.registry('item', event => {
  event.create('tuning_fork')
    .texture('minecraft:item/amethyst_shard')
    .maxStackSize(1)
    .tooltip('§7Резонатор, улавливающий дрожь Мембраны')
    .tooltip('§8Акт I · инструмент наблюдателя')

  event.create('fabric_shard')
    .texture('minecraft:item/echo_shard')
    .tooltip('§7Осколок застывшей ткани реальности')
    .tooltip('§8Сырьё для Ядра Монолита')

  event.create('monolith_core')
    .texture('minecraft:item/nether_star')
    .glow(true)
    .tooltip('§bЯдро Монолита')
    .tooltip('§7Сгусток плотности, замедляющий схлопывание')

  event.create('silencer')
    .texture('minecraft:item/recovery_compass')
    .maxStackSize(1)
    .tooltip('§7Глушитель Шума')
    .tooltip('§8Подавляет локальные колебания')

  event.create('measurer')
    .texture('minecraft:item/spyglass')
    .maxStackSize(1)
    .tooltip('§7Измеритель Шума и Натяжения')
    .tooltip('§8Акт I · показывает состояние слоя')

  event.create('fabric_piercer')
    .texture('minecraft:item/trident')
    .maxStackSize(1)
    .glow(true)
    .tooltip('§dПробойник Ткани')
    .tooltip('§7Вскрывает разломы при Шуме ≥ 75%')
})
