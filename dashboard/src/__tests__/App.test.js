import { render, screen } from '@testing-library/react';
import App from '../App';
import { CSV_URL } from '../constants/app';
import { TOOLTIP_FORMATTERS } from '../utils/chartConfigUtils';

// Render the data a chart receives without needing an SVG layout engine.
jest.mock('react-apexcharts', () => ({ type, series, options }) => {
  if (type === 'scatter') {
    return <output aria-label="pairs">{series[0].data.map(({ x, y }) => `${x}/${y}`).join(',')}</output>;
  }
  if (type === 'line' && options.xaxis.type === 'datetime') {
    return series.map(({ name, data }) => (
      <output key={name} aria-label={name}>
        {data.map(({ y }) => y ?? 'gap').join(',')}
      </output>
    ));
  }
  return null;
});

const originalFetch = global.fetch;

afterEach(() => {
  global.fetch = originalFetch;
});

function showReadings(latest) {
  const timestamp = minutes => new Date(Date.now() - minutes * 60000).toISOString();
  const csv = [
    'Timestamp,IndoorAirQuality,OutdoorAirQuality,SwitchState,VentilationState,Reason',
    `${timestamp(15)},11,40,PURPLEAIR,ON,OK`,
    `${timestamp(1)},${latest},PURPLEAIR,ON,OK`,
    ''
  ].join('\n');
  global.fetch = async url => ({ ok: url === CSV_URL, text: async () => csv });
  render(<App />);
}

test.each([
  ['N/A,85', 'N/A', '85.0', '11,gap', '40,85'],
  ['0,N/A', '0.0', 'N/A', '11,0', '40,gap'],
  [',0', 'N/A', '0.0', '11,gap', '40,0'],
  ['N/A,N/A', 'N/A', 'N/A', '11,gap', '40,gap']
])('keeps available AQI and gaps for %s', async (latest, indoor, outdoor, indoorLine, outdoorLine) => {
  showReadings(latest);
  const gaps = await screen.findAllByText('N/A');
  expect(gaps).toHaveLength([indoor, outdoor].filter(value => value === 'N/A').length);
  for (const value of [indoor, outdoor].filter(value => value !== 'N/A')) {
    expect(screen.getByText(value)).toBeTruthy();
  }
  expect(screen.getByLabelText('Indoor').textContent).toBe(indoorLine);
  expect(screen.getByLabelText('Outdoor').textContent).toBe(outdoorLine);
  expect(screen.getByLabelText('pairs').textContent).toBe('40/11');
});

test('shows zero AQI in the tooltip', () => {
  expect(TOOLTIP_FORMATTERS.aqi(0)).toBe('0.0 AQI');
  expect(TOOLTIP_FORMATTERS.aqi(null)).toBe('No data');
});
