import { fireEvent, render, screen } from '@testing-library/react';
import axios from 'axios';
import App from './App';

jest.mock('axios', () => ({ get: jest.fn(), post: jest.fn() }));

test('the dashboard requests and displays the vehicle count', async () => {
  axios.get.mockResolvedValueOnce({ data: { total: 7, violators: 2, avg_speed: 38 } })
    .mockResolvedValueOnce({ data: {} });
  render(<App />);
  expect(screen.getByRole('heading', { name: 'RoadSentinel AI' })).toBeInTheDocument();
  expect(await screen.findByText(/Total: 7/)).toBeInTheDocument();
  expect(axios.get).toHaveBeenCalledWith('/risk-reports');
});

test("rejects unsupported uploads before sending files", async () => {
  axios.get.mockResolvedValue({data:{}});
  render(<App />);
  fireEvent.change(screen.getByLabelText("Traffic sample"), {
    target:{files:[new File(["demo"],"sample.txt",{type:"text/plain"})]}
  });
  expect(await screen.findByRole("status")).toHaveTextContent("MP4");
  expect(axios.post).not.toHaveBeenCalled();
});

test('renders synthetic data without a model', async () => {
  axios.get.mockResolvedValue({data:{}});
  axios.post.mockResolvedValue({data:{results:[{plate:'DEMO-001',speed:24,risk:{level:'Low',score:18},flags:[]}]}});
  render(<App />);
  fireEvent.click(screen.getByText('Load synthetic sample'));
  expect(await screen.findByText('DEMO-001')).toBeInTheDocument();
});
