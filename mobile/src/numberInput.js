// Each group sets a break. The last group takes the remaining digits up to the limit.
export function formatDigits(value, groups, limit) {
  let digits = value.replace(/\D/g, '').slice(0, limit)
  const parts = []
  for (const size of groups) {
    if (digits.length <= size) break
    parts.push(digits.slice(0, size))
    digits = digits.slice(size)
  }
  return [...parts, digits].join(' ')
}

export function localPhone(value, country) {
  const { dial_code, example, maximum_digits } = country
  let digits = value.replace(/\D/g, '')
  if (value.trimStart().startsWith('+')) {
    if (!('+' + digits).startsWith(dial_code)) return ''
    digits = digits.slice(dial_code.length - 1)
  }
  const groups = example.split(' ').slice(0, -1).map((part) => part.length)
  return formatDigits(digits, groups, maximum_digits)
}

export function internationalPhone(value, countries) {
  const prefix = value.trimStart().startsWith('+') ? '+' : ''
  const number = prefix + value.replace(/\D/g, '')
  const country = countries.find((item) => number.startsWith(item.dial_code))
  if (!country) return prefix + formatDigits(number, [3, 3, 3, 3], 15)
  return (country.dial_code + ' ' + localPhone(number, country)).trimEnd()
}

export function updateNumber(event, previous, format) {
  const input = event.target
  let value = input.value
  let cursor = input.selectionStart
  // Backspace/Delete next to a separator should remove a digit, not reinsert the space.
  if (previous.length === value.length + 1 && previous[cursor] === ' ') {
    if (event.inputType === 'deleteContentBackward') {
      value = value.slice(0, cursor - 1) + value.slice(cursor)
      cursor--
    } else if (event.inputType === 'deleteContentForward') {
      value = value.slice(0, cursor) + value.slice(cursor + 1)
    }
  }
  const formatted = format(value)
  if (cursor < value.length && event.inputType?.startsWith('insert') &&
      formatted.replace(/\D/g, '').length < value.replace(/\D/g, '').length) {
    // A full field must not lose its last digit when typing in the middle.
    input.value = previous
    cursor = Math.max(0, cursor - (value.length - previous.length))
  } else {
    input.value = formatted
    cursor = format(value.slice(0, cursor)).length
  }
  input.setSelectionRange(cursor, cursor)
  return input.value
}
