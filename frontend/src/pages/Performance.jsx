import { Metrics, Table } from '../components/Results'
import { num } from '../utils/harvest'
import report from '../../../reports/demand/metrics.json'
import actual from '../../../reports/demand/actual.svg'
import residuals from '../../../reports/demand/residuals.svg'
import importance from '../../../reports/demand/importance.svg'
import comparison from '../../../reports/demand/comparison.svg'

const { train, test } = report
const gain = 100 * (1 - test.B['MAE (kg)'] / test.mean['MAE (kg)'])
const plots = [
  [actual, 'Actual versus predicted demand', 'Points closer to the diagonal represent smaller errors. Estimates tend to cluster toward the middle.'],
  [residuals, 'Residual distribution', 'Median actual minus predicted demand for B was ' + test.B.residual_quantiles_kg['0.5'].toFixed(2) + ' kg. Positive errors mean underestimation.'],
  [importance, 'Feature importance', 'Arrivals and district have the largest importance in Model B. These weights do not show causation.'],
  [comparison, 'Model comparison', 'Both forests reduced test error compared with predicting the training mean. Lower error is better.'],
]

export default function Performance() {
  return <div className="report performance">
    <div className="harvest-head"><div>
      <div className="eyebrow">Synthetic data · Selected Model {report.selected}</div>
      <h2>Random Forest Regression</h2>
      <p>{report.parameters.n_estimators} decision trees · chronological split</p>
    </div></div>
    <Metrics items={[['Synthetic records', num(train.rows + test.rows)], ['Training records', num(train.rows)],
      ['Testing records', num(test.rows)], ['Test MAE reduction vs mean', gain.toFixed(2) + '%']]} />
    <Table title="Forecast errors by partition" columns={['Estimator', 'Partition', 'MAE (kg)', 'RMSE (kg)', 'R²']}
      rows={['B', 'A', 'mean'].flatMap(key => [train, test].map(group => {
        const m = group[key]
        return [{ B: 'B · no price', A: 'A · with price', mean: 'Training mean' }[key],
          group === train ? 'Training' : 'Testing', m['MAE (kg)'].toFixed(2), m['RMSE (kg)'].toFixed(2), m['R²'].toFixed(3)]
      }))} />
    <p>Model A had lower test error, but generated prices may reveal demand. Model B excludes price to reduce leakage. Its larger errors on later dates suggest overfitting. R² measures fit relative to the mean. These synthetic results cannot establish real-world forecast accuracy.</p>
    {plots.map(([src, title, text]) => <section key={title} className="card plot">
      <h3>{title}</h3><p>{text}</p>
      <a aria-label={'Open full-size chart · ' + title} href={src} target="_blank" rel="noreferrer"><img src={src} alt={title + ' on synthetic data'} /><span>Open full-size chart ↗</span></a>
    </section>)}
  </div>
}
