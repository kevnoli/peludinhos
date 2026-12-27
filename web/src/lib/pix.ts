/**
 * Static Pix "BR Code" (the string behind a Pix QR code and "Pix copia e cola"),
 * per the Banco Central EMV-QRCPS spec. Any bank app can scan or paste it.
 */
export interface PixPayloadInput {
  key: string
  /** Receiver name, max 25 chars (accents are stripped). */
  name: string
  /** Receiver city, max 15 chars (accents are stripped). */
  city: string
  /** Optional message shown to the payer (bank apps may ignore it). */
  description?: string
}

function ascii(s: string, max: number): string {
  return s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^\x20-\x7E]/g, '')
    .trim()
    .slice(0, max)
    .trimEnd()
}

function field(id: string, value: string): string {
  return id + String(value.length).padStart(2, '0') + value
}

/** CRC16-CCITT (poly 0x1021, init 0xFFFF), as required by field 63. */
export function crc16(payload: string): string {
  let crc = 0xffff
  for (let i = 0; i < payload.length; i++) {
    crc ^= payload.charCodeAt(i) << 8
    for (let b = 0; b < 8; b++) {
      crc = crc & 0x8000 ? (crc << 1) ^ 0x1021 : crc << 1
      crc &= 0xffff
    }
  }
  return crc.toString(16).toUpperCase().padStart(4, '0')
}

export function validPixKey(key: string) {
  return /^[\x21-\x7e]{1,77}$/.test(key.trim())
}

export function pixPayload(input: PixPayloadInput): string {
  if (!validPixKey(input.key)) return ''
  const key = field('01', input.key.trim())
  // Field 26 holds at most 99 chars: GUI (18) + key + description (4 + text).
  const room = Math.min(40, 99 - 18 - key.length - 4)
  const description = input.description && room > 0 ? ascii(input.description, room) : ''
  const account = field('00', 'br.gov.bcb.pix') + key + (description ? field('02', description) : '')

  let payload =
    field('00', '01') +
    field('26', account) +
    field('52', '0000') +
    field('53', '986') +
    field('58', 'BR') +
    field('59', ascii(input.name, 25) || 'Doacao') +
    field('60', ascii(input.city, 15) || 'Brasil') +
    field('62', field('05', '***'))

  payload += '6304'
  return payload + crc16(payload)
}
