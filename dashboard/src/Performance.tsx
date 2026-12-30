import rgb from '../../docs/results/spatial-rgb-v1.json'
import patch from '../../docs/results/patchcore-r18-v1.json'

export function Performance() {
  return <div className="space-y-6">
    {(['bottle', 'grid'] as const).map(category => {
      const rows = [rgb.categories[category], patch.categories[category]]
      return <section key={category} className="panel overflow-hidden">
        <h2 className="panel-title capitalize">{category}</h2>
        <div className="grid sm:grid-cols-2">
          {rows.map(({ model, image, pixel }) =>
            <article key={model.method} className="border-line p-6 even:border-t sm:even:border-t-0 sm:even:border-l">
              <h3 className="mb-4 font-semibold">{model.method}</h3>
              <p className="mb-2 text-sm text-muted">{image.tp} of {image.tp + image.fn} defects detected · {image.fp} false alarms on {image.fp + image.tn} good images</p>
              <div className="mb-5 h-2 overflow-hidden rounded-full bg-slate-100">
                <div className="h-full bg-brand" style={{ width: image.recall * 100 + '%' }} />
              </div>
              <dl className="grid grid-cols-2 gap-4 text-sm">
                {Object.entries({ 'Image AUROC': image.auroc, 'Image AP': image.ap,
                  Recall: image.recall, Precision: image.precision, 'Pixel AP': pixel.ap,
                  'Pixel IoU': pixel.iou }).map(([label, value]) =>
                  <div key={label}><dt className="text-muted">{label}</dt>
                    <dd className="font-semibold tabular-nums">{value.toFixed(4)}</dd></div>)}
              </dl>
              <p className="mt-4 text-xs text-muted">Fit revision {model.runtime.git.slice(0, 7)} · {model.validation_count} calibration images</p>
            </article>)}
        </div>
      </section>
    })}
    <p className="text-sm text-muted">Bars show recall. AP summarizes precision across recall levels. Pixel IoU measures mask overlap at the calibrated threshold.</p>
  </div>
}
