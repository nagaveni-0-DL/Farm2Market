import { useText } from '../language'
export function Field({ label, ...props }) {
  return <label>{label}<input type="number" step="any" required {...props} /></label>
}

export function Choice({ label, options, ...props }) {
  const t = useText()
  return <label>{label}
    <select required disabled={!options.length} {...props}>
      <option value="">{options.length ? t('Choose') : t('No options available')}</option>
      {options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
    </select>
  </label>
}
