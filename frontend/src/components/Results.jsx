import { num } from '../utils/harvest'

export function Metrics({ items }) {
  return <div className="metrics">{items.map(([label, value, href]) => {
    const Tag = href ? 'a' : 'div'
    return <Tag key={label} href={href} className="card">
      <span>{label}{href && ' ↗'}</span><strong>{value}</strong>
    </Tag>
  })}</div>
}

export function Bars({ title, rows, format = num, limit }) {
  const max = limit || Math.max(...rows.map(([, n]) => Math.abs(n))) || 1
  return <section className="card chart">
    <h3>{title}</h3>
    {rows.map(([name, amount]) => <div key={name} className="bar">
      <div><span>{name}</span><b>{format(amount)}{limit > 0 && <span className="share"> · {num(100 * amount / limit)}%</span>}</b></div>
      <div className="track" aria-hidden="true"><div style={{ width: Math.abs(amount) / max * 100 + '%' }} /></div>
    </div>)}
  </section>
}

export function Table({ title, columns, rows, empty }) {
  return <section className="card ledger">
    <h3>{title}</h3>
    {rows.length ? <div className="scroll" tabIndex={0} role="region" aria-label={title}>
      <table aria-label={title}>
        <thead><tr>{columns.map(col => <th key={col} scope="col">{col}</th>)}</tr></thead>
        <tbody>{rows.map(([label, ...cells], index) =>
          <tr key={index}><th scope="row">{label}</th>
            {cells.map((cell, i) => <td key={columns[i + 1]} data-label={columns[i + 1]}>{cell}</td>)}
          </tr>)}</tbody>
      </table>
    </div> : <p>{empty}</p>}
  </section>
}
