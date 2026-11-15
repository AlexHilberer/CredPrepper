import { useState } from 'react';
import { niceMax } from './chartScale.js';
import { formatShortDay } from '../../shared/lib/format.js';

const SERIES = [
  { key: 'submitted', label: 'Submitted' },
  { key: 'verified', label: 'Verified' },
];
const WIDTH = 720;
const HEIGHT = 240;
const PAD = { top: 16, right: 12, bottom: 28, left: 36 };
const PLOT_WIDTH = WIDTH - PAD.left - PAD.right;
const PLOT_HEIGHT = HEIGHT - PAD.top - PAD.bottom;

export default function ActivityChart({ weeks }) {
  const [hovered, setHovered] = useState(null);
  const [isTable, setIsTable] = useState(false);
  const maximum = niceMax(Math.max(...weeks.flatMap(week => SERIES.map(series => week[series.key]))));
  const x = index => PAD.left + (weeks.length === 1 ? PLOT_WIDTH / 2 : (index * PLOT_WIDTH) / (weeks.length - 1));
  const y = value => PAD.top + PLOT_HEIGHT - (value / maximum) * PLOT_HEIGHT;
  const ticks = [0, 1, 2, 3, 4].map(step => (maximum * step) / 4);
  const slot = PLOT_WIDTH / Math.max(weeks.length - 1, 1);

  return (
    <div className="activity">
      <div className="activity-head">
        <ul className="chart-legend">
          {SERIES.map(series => (
            <li key={series.key}>
              <span className={`legend-swatch series-${series.key}`} />
              {series.label}
            </li>
          ))}
        </ul>
        <button type="button" className="button button-text" onClick={() => setIsTable(!isTable)}>
          {isTable ? 'Show chart' : 'Show table'}
        </button>
      </div>
      {isTable ? (
        <table className="data-table">
          <thead>
            <tr>
              <th>Week of</th>
              {SERIES.map(series => (
                <th key={series.key} className="number">
                  {series.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {weeks.map(week => (
              <tr key={week.week}>
                <td>{formatShortDay(week.week)}</td>
                {SERIES.map(series => (
                  <td key={series.key} className="number">
                    {week[series.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="chart-scroll">
          <div className="chart-frame" onMouseLeave={() => setHovered(null)}>
            <svg
              viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
              role="img"
              aria-label="Questions submitted and verified per week over the last 12 weeks"
            >
              {ticks.map(tick => (
                <g key={tick}>
                  <line className="chart-grid" x1={PAD.left} x2={WIDTH - PAD.right} y1={y(tick)} y2={y(tick)} />
                  <text className="chart-axis" x={PAD.left - 8} y={y(tick)} dy="0.32em" textAnchor="end">
                    {tick}
                  </text>
                </g>
              ))}
              {weeks.map(
                (week, index) =>
                  (weeks.length - 1 - index) % 2 === 0 && (
                    <text key={week.week} className="chart-axis" x={x(index)} y={HEIGHT - 8} textAnchor="middle">
                      {formatShortDay(week.week)}
                    </text>
                  ),
              )}
              {hovered !== null && (
                <line
                  className="chart-crosshair"
                  x1={x(hovered)}
                  x2={x(hovered)}
                  y1={PAD.top}
                  y2={PAD.top + PLOT_HEIGHT}
                />
              )}
              {SERIES.map(series => (
                <g key={series.key} className={`series-${series.key}`}>
                  <polyline
                    className="chart-line"
                    points={weeks.map((week, index) => `${x(index)},${y(week[series.key])}`).join(' ')}
                  />
                  {hovered !== null && (
                    <circle className="chart-dot" cx={x(hovered)} cy={y(weeks[hovered][series.key])} r="5" />
                  )}
                </g>
              ))}
              {weeks.map((week, index) => (
                <rect
                  key={week.week}
                  className="chart-hit"
                  x={x(index) - slot / 2}
                  y={PAD.top}
                  width={slot}
                  height={PLOT_HEIGHT}
                  onMouseEnter={() => setHovered(index)}
                  onPointerDown={() => setHovered(index)}
                />
              ))}
            </svg>
            {hovered !== null && (
              <div
                className="chart-tooltip"
                style={{ left: `clamp(75px, ${(x(hovered) / WIDTH) * 100}%, calc(100% - 75px))` }}
              >
                <strong>Week of {formatShortDay(weeks[hovered].week)}</strong>
                {SERIES.map(series => (
                  <span key={series.key}>
                    <span className={`legend-swatch series-${series.key}`} />
                    {series.label}
                    <b>{weeks[hovered][series.key]}</b>
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
