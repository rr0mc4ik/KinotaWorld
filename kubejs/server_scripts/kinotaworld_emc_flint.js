// Remove the Botania conversion that bypasses the EMC price of gunpowder.
// Keep the reverse recipe and all other gunpowder recipes available.
ServerEvents.recipes(event => {
  event.remove({ id: 'botania:mana_infusion/flint_to_gunpowder' })
})
