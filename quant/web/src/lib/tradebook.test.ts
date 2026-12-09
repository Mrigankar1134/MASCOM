import { describe, expect, it } from 'vitest'
import {
  checkFile, detectColumns, detectDelimiter, extensionOf, fmtBytes, parseCsv, previewCsv, safeUploadName, stampIST, uploadUrl,
} from './tradebook'

// 2026-12-09 08:48:05 UTC = 14:18:05 IST
const NOW = new Date(Date.UTC(2026, 11, 9, 8, 48, 5))

describe('safeUploadName', () => {
  it('prefixes the IST stamp and keeps a clean name as it is', () => {
    expect(stampIST(NOW)).toBe('20261209-141805')
    expect(safeUploadName('tradebook.csv', NOW)).toBe('web-20261209-141805-tradebook.csv')
  })

  it('keeps only letters, digits, dot, underscore and hyphen', () => {
    const name = safeUploadName('Trade Book (FY 26-27) ₹ final!.CSV', NOW)
    expect(name).toBe('web-20261209-141805-Trade-Book-FY-26-27-final.csv')
    expect(name).toMatch(/^[A-Za-z0-9._-]+$/)
  })

  it('cannot produce a path, a hidden file or a parent reference', () => {
    for (const evil of ['../../etc/passwd.csv', '..\\..\\boot.csv', '/abs/path/t.csv', '.htaccess.csv', '....csv', 'a/../../b.pdf']) {
      const name = safeUploadName(evil, NOW)
      expect(name).toMatch(/^web-20261209-141805-[A-Za-z0-9._-]+$/)
      expect(name).not.toContain('..')
      expect(name).not.toContain('/')
    }
    expect(safeUploadName('../../etc/passwd.csv', NOW)).toBe('web-20261209-141805-passwd.csv')
  })

  it('is never longer than 80 characters and keeps the extension', () => {
    const name = safeUploadName(`${'very-long-name-'.repeat(20)}.pdf`, NOW)
    expect(name.length).toBeLessThanOrEqual(80)
    expect(name.endsWith('.pdf')).toBe(true)
    expect(name.startsWith('web-20261209-141805-very-long-name-')).toBe(true)
  })

  it('falls back to a plain stem when nothing usable is left', () => {
    expect(safeUploadName('₹₹₹.csv', NOW)).toBe('web-20261209-141805-tradebook.csv')
    expect(safeUploadName('', NOW)).toBe('web-20261209-141805-tradebook')
  })
})

describe('checkFile', () => {
  const rules = { accepts: ['csv', 'pdf'], max_bytes: 2_000_000 }
  it('accepts csv and pdf under the limit', () => {
    expect(checkFile({ name: 'a.csv', size: 10 }, rules)).toBeNull()
    expect(checkFile({ name: 'NOTE.PDF', size: 1_999_999 }, rules)).toBeNull()
  })
  it('refuses other types, empty files and files over the limit, in plain words', () => {
    expect(checkFile({ name: 'a.xlsx', size: 10 }, rules)).toMatch(/\.xlsx file.*Only \.csv or \.pdf/)
    expect(checkFile({ name: 'noext', size: 10 }, rules)).toMatch(/no extension/)
    expect(checkFile({ name: 'a.csv', size: 0 }, rules)).toBe('This file is empty.')
    expect(checkFile({ name: 'a.csv', size: 3_100_000 }, rules)).toMatch(/3\.1 MB.*limit is 2 MB/)
  })
  it('formats sizes', () => {
    expect(fmtBytes(512)).toBe('512 bytes')
    expect(fmtBytes(48_300)).toBe('48 KB')
    expect(extensionOf('x.tar.GZ')).toBe('gz')
  })
})

describe('CSV reading', () => {
  it('handles quotes, doubled quotes, CRLF and a byte-order mark', () => {
    const rows = parseCsv('﻿a,b\r\n"x, y","say ""hi"""\r\n\r\n1,2\n')
    expect(rows).toEqual([['a', 'b'], ['x, y', 'say "hi"'], ['1', '2']])
  })
  it('detects semicolons and tabs', () => {
    expect(detectDelimiter('date;symbol;qty\n1;2;3')).toBe(';')
    expect(detectDelimiter('date\tsymbol\tqty')).toBe('\t')
    expect(detectDelimiter('date,symbol,qty')).toBe(',')
  })
})

describe('detectColumns', () => {
  it('reads a Zerodha tradebook', () => {
    const headers = ['symbol', 'isin', 'trade_date', 'exchange', 'segment', 'series', 'trade_type', 'auction', 'quantity', 'price', 'trade_id', 'order_id', 'order_execution_time']
    const { columns, missing } = detectColumns(headers)
    expect(missing).toEqual([])
    expect(columns).toEqual({ date: 'trade_date', symbol: 'symbol', side: 'trade_type', qty: 'quantity', price: 'price' })
  })
  it('reads headers written for people', () => {
    const { columns, missing } = detectColumns(['Date & Time', 'Scrip Name', 'Buy/Sell', 'Traded Qty', 'Avg. Price', 'Exchange'])
    expect(missing).toEqual([])
    expect(columns).toEqual({ date: 'Date & Time', symbol: 'Scrip Name', side: 'Buy/Sell', qty: 'Traded Qty', price: 'Avg. Price' })
  })
  it('reports what is missing and never uses one header twice', () => {
    expect(detectColumns(['Symbol', 'Quantity', 'Price']).missing).toEqual(['date', 'side'])
    // "Order Type" is MARKET / LIMIT, not buy or sell: it must not be taken for the side.
    expect(detectColumns(['Date', 'Symbol', 'Order Type', 'Qty', 'Price']).missing).toEqual(['side'])
    expect(detectColumns(['Trade Date', 'Settlement Date', 'Symbol', 'Side', 'Qty', 'Price']).columns.date).toBe('Trade Date')
  })
})

describe('previewCsv', () => {
  it('counts the trades and names the columns', () => {
    const p = previewCsv('symbol,trade_date,trade_type,quantity,price\nSONACOMS,2026-12-09,buy,39,977.70\nTECHM,2026-12-09,buy,30,958.45\n')
    expect(p.ok).toBe(true)
    expect(p.rows).toBe(2)
    expect(p.problem).toBeNull()
    expect(p.columns.symbol).toBe('symbol')
  })
  it('fails clearly when columns are missing', () => {
    const p = previewCsv('Symbol,Quantity,Price\nSONACOMS,39,977.70\n')
    expect(p.ok).toBe(false)
    expect(p.missing).toEqual(['date', 'side'])
    expect(p.problem).toBe(
      'This file has no column for the trade date and buy or sell. A tradebook needs one column each for the trade date, stock symbol, ' +
      'buy or sell, quantity and price. The columns in this file are: Symbol, Quantity, Price.',
    )
  })
  it('says so when the file is not a tradebook at all, is empty, or has no trades', () => {
    expect(previewCsv('Name,Email\nA,b@c.d\n').problem).toMatch(/does not look like a tradebook/)
    expect(previewCsv('').problem).toMatch(/empty/)
    expect(previewCsv('\n\n').problem).toMatch(/empty/)
    const p = previewCsv('date,symbol,side,qty,price\n')
    expect(p.ok).toBe(false)
    expect(p.problem).toMatch(/no trades/)
  })
})

describe('uploadUrl', () => {
  it('resolves the folder against the site, wherever the site lives', () => {
    expect(uploadUrl('upload/trades/', 'web-1-a.csv', 'https://q.example/')).toBe('https://q.example/upload/trades/web-1-a.csv')
    expect(uploadUrl('upload/trades', 'web-1-a.csv', 'https://q.example/nested/site/index.html')).toBe('https://q.example/nested/site/upload/trades/web-1-a.csv')
  })
  it('never leaves the origin', () => {
    expect(uploadUrl('https://evil.example/u/', 'a.csv', 'https://q.example/')).toBeNull()
    expect(uploadUrl('//evil.example/u/', 'a.csv', 'https://q.example/')).toBeNull()
  })
})
