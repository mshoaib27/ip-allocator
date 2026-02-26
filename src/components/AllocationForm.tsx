import { useState } from 'react';
import { Customer, Environment, AllocationResult } from '../types';

interface Props {
  customers: Customer[];
  environments: Environment[];
  onSubmit: (customerName: string, envId: number, count: number) => void;
}

export default function AllocationForm({ customers, environments, onSubmit }: Props) {
  const [customerName, setCustomerName] = useState('');
  const [envId, setEnvId] = useState('');
  const [count, setCount] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState<AllocationResult | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    
    if (!customerName || !envId || !count) {
      setError('All fields are required');
      return;
    }
    
    onSubmit(customerName, parseInt(envId), parseInt(count));
    setResult(null);
  };

  return (
    <div className="bg-white p-6 rounded-lg shadow max-w-md">
      <h2 className="text-2xl font-bold mb-4">Allocate IPs</h2>
      <form onSubmit={handleSubmit}>
        <select
          value={customerName}
          onChange={(e) => setCustomerName(e.target.value)}
          className="w-full px-3 py-2 border rounded mb-4"
        >
          <option value="">Select Customer</option>
          {customers.map((c) => (
            <option key={c.id} value={c.name}>{c.name}</option>
          ))}
        </select>

        <select
          value={envId}
          onChange={(e) => setEnvId(e.target.value)}
          className="w-full px-3 py-2 border rounded mb-4"
        >
          <option value="">Select Environment</option>
          {environments.map((e) => (
            <option key={e.id} value={e.id}>{e.name}</option>
          ))}
        </select>

        <input
          type="number"
          value={count}
          onChange={(e) => setCount(e.target.value)}
          placeholder="Number of servers"
          min="1"
          className="w-full px-3 py-2 border rounded mb-4"
        />
        
        {error && <p className="text-red-500 mb-4">{error}</p>}
        
        <button
          type="submit"
          className="w-full bg-blue-600 text-white py-2 rounded hover:bg-blue-700"
        >
          Allocate
        </button>
      </form>

      {result && (
        <div className="mt-4 p-4 bg-green-50 border border-green-200 rounded">
          <p className="font-bold text-green-800">Allocation Successful!</p>
          <p className="text-sm mt-2">IPs: {result.ips.join(', ')}</p>
          <p className="text-sm">Subnet: {result.subnet}</p>
        </div>
      )}
    </div>
  );
}