import { Customer } from '../types';

interface Props {
  customers: Customer[];
  onSelectCustomer: (customer: Customer) => void;
  onDeleteCustomer: (name: string) => void;
}

export default function Dashboard({ customers, onSelectCustomer, onDeleteCustomer }: Props) {
  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Customers</h2>
      {customers.length === 0 ? (
        <p className="text-gray-500">No customers yet</p>
      ) : (
        <div className="grid gap-4">
          {customers.map((customer) => (
            <div key={customer.id} className="bg-white p-4 rounded-lg shadow hover:shadow-lg cursor-pointer">
              <div className="flex justify-between items-center">
                <div onClick={() => onSelectCustomer(customer)}>
                  <h3 className="font-bold text-lg">{customer.name}</h3>
                  <p className="text-sm text-gray-600">ID: {customer.id}</p>
                  <p className="text-sm text-gray-600">Allocations: {Object.keys(customer.envs).length}</p>
                </div>
                <button
                  onClick={() => onDeleteCustomer(customer.name)}
                  className="px-3 py-1 bg-red-500 text-white rounded hover:bg-red-600"
                >
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}