import Dashboard from './components/Dashboard';
import 'bootstrap/dist/css/bootstrap.min.css';

function App() {
  return (
    <div>
      <div className="bg-primary text-white p-3 text-center">
        <h1>RoadSentinel AI</h1>
      </div>
      <Dashboard />
    </div>
  );
}

export default App;