export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  role_id: number;
  factory_id: number | null;
  last_login_at: string | null;
  created_at: string;
  role_name: string | null;
  role_display_name: string | null;
  permissions: string[];
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Factory {
  id: number;
  code: string;
  name: string;
  location: string;
  country: string;
  timezone: string;
  daily_capacity_units: number;
  is_active: boolean;
}

export interface Department {
  id: number;
  factory_id: number;
  code: string;
  name: string;
  head_name: string | null;
  target_efficiency_pct: number;
}

export interface Product {
  id: number;
  sku: string;
  name: string;
  category: string;
  unit: string;
  standard_cycle_time_min: number;
  unit_price: number;
  unit_cost: number;
  stock_quantity: number;
  reorder_level: number;
}

export interface ProductionOrder {
  id: number;
  order_number: string;
  product_id: number;
  factory_id: number;
  target_quantity: number;
  completed_quantity: number;
  scrap_quantity: number;
  priority: string;
  status: string;
  planned_start: string;
  due_date: string;
  actual_start: string | null;
  actual_end: string | null;
  notes: string | null;
  created_at: string;
  product_name: string | null;
  factory_name: string | null;
}

export interface ProductionBatch {
  id: number;
  batch_number: string;
  production_order_id: number;
  quantity_produced: number;
  quantity_rejected: number;
  status: string;
  manufactured_at: string;
  raw_material_lot: string | null;
}

export interface Machine {
  id: number;
  machine_code: string;
  name: string;
  machine_type: string;
  manufacturer: string;
  model_number: string;
  serial_number: string;
  factory_id: number;
  department_id: number;
  status: string;
  operating_hours: number;
  utilization_pct: number;
  health_score: number;
  failure_risk_level: string;
  rated_capacity_per_hour: number;
  last_maintenance_at: string | null;
  next_maintenance_due: string | null;
}

export interface SensorReading {
  id: number;
  machine_id: number;
  temperature_c: number;
  vibration_mm_s: number;
  pressure_bar: number;
  rpm: number;
  power_kw: number;
  anomaly_flag: boolean;
  recorded_at: string;
}

export interface MaintenanceRecord {
  id: number;
  machine_id: number;
  maintenance_type: string;
  priority: string;
  status: string;
  title: string;
  description: string;
  assigned_to: string | null;
  scheduled_date: string;
  completed_at: string | null;
  cost: number;
  downtime_hours: number;
}

export interface InventoryItem {
  id: number;
  warehouse_id: number;
  raw_material_id: number;
  quantity_on_hand: number;
  reserved_quantity: number;
  bin_location: string;
  material_sku: string | null;
  material_name: string | null;
  warehouse_name: string | null;
  reorder_point: number | null;
  unit_cost: number | null;
  is_low_stock: boolean;
}

export interface Warehouse {
  id: number;
  code: string;
  name: string;
  factory_id: number;
  location: string;
  capacity_sqm: number;
  is_active: boolean;
}

export interface Supplier {
  id: number;
  code: string;
  name: string;
  contact_person: string;
  email: string;
  phone: string;
  lead_time_days: number;
  reliability_score: number;
}

export interface RawMaterial {
  id: number;
  sku: string;
  name: string;
  category: string;
  unit: string;
  unit_cost: number;
  reorder_point: number;
  safety_stock: number;
  supplier_id: number | null;
}

export interface PurchaseOrder {
  id: number;
  po_number: string;
  supplier_id: number;
  warehouse_id: number;
  status: string;
  total_amount: number;
  expected_delivery: string;
  received_at: string | null;
  items: { id: number; raw_material_id: number; quantity: number; unit_cost: number }[];
}

export interface QualityInspection {
  id: number;
  inspection_code: string;
  batch_id: number;
  inspector_name: string;
  sample_size: number;
  passed_count: number;
  rejected_count: number;
  quality_score: number;
  result: string;
  inspected_at: string;
  notes: string | null;
}

export interface DefectRecord {
  id: number;
  inspection_id: number;
  defect_type: string;
  severity: string;
  quantity: number;
  root_cause: string;
  disposition: string;
  created_at: string;
}

export interface CorrectiveAction {
  id: number;
  defect_id: number;
  action_title: string;
  owner_name: string;
  status: string;
  due_date: string;
  completed_at: string | null;
  verification_notes: string | null;
}

export interface Employee {
  id: number;
  employee_code: string;
  full_name: string;
  email: string;
  job_title: string;
  department_id: number;
  skills: string[];
  hourly_rate: number;
  hire_date: string;
  status: string;
  productivity_score: number;
}

export interface ShiftSchedule {
  id: number;
  employee_id: number;
  shift_date: string;
  shift_name: string;
  start_time: string;
  end_time: string;
  assigned_line: string;
}

export interface Customer {
  id: number;
  customer_code: string;
  name: string;
  industry: string;
  contact_name: string;
  email: string;
  phone: string;
  tier: string;
}

export interface CustomerOrder {
  id: number;
  order_number: string;
  customer_id: number;
  priority: string;
  status: string;
  total_amount: number;
  order_date: string;
  delivery_due_date: string;
  delivered_at: string | null;
  items: { id: number; product_id: number; quantity: number; unit_price: number }[];
}

export interface NotificationItem {
  id: number;
  category: string;
  severity: string;
  title: string;
  message: string;
  entity_type: string | null;
  entity_id: string | null;
  is_read: boolean;
  created_at: string;
}

export interface MLModelRecord {
  id: number;
  model_key: string;
  display_name: string;
  algorithm: string;
  task_type: string;
  version: string;
  training_rows: number;
  validation_metrics: Record<string, any>;
  feature_names: string[];
  trained_at: string;
  is_active: boolean;
}

export interface BOMItem {
  id: number;
  raw_material_id: number;
  quantity_per_unit: number;
  scrap_allowance_pct: number;
  unit: string;
  material_sku: string | null;
  material_name: string | null;
  unit_cost: number | null;
}

export interface BillOfMaterials {
  id: number;
  product_id: number;
  product_sku: string | null;
  product_name: string | null;
  version: string;
  is_active: boolean;
  yield_pct: number;
  notes: string | null;
  created_at: string;
  items: BOMItem[];
}

export interface MRPRecommendation {
  id: number;
  mrp_run_id: number;
  raw_material_id: number;
  material_sku: string | null;
  material_name: string | null;
  unit: string | null;
  gross_requirement: number;
  available_stock: number;
  on_order_qty: number;
  net_shortage: number;
  suggested_order_qty: number;
  recommended_supplier_id: number | null;
  supplier_name: string | null;
  estimated_cost: number;
  status: string;
  purchase_order_id: number | null;
}

export interface MRPRun {
  id: number;
  run_code: string;
  factory_id: number | null;
  horizon_days: number;
  status: string;
  orders_analyzed: number;
  total_shortages: number;
  estimated_procurement_cost: number;
  created_by: string;
  created_at: string;
  recommendations: MRPRecommendation[];
}

export interface ShipmentEvent {
  id: number;
  shipment_id: number;
  location: string;
  event_status: string;
  details: string | null;
  occurred_at: string;
}

export interface ShipmentRecord {
  id: number;
  shipment_number: string;
  direction: string;
  customer_order_id: number | null;
  purchase_order_id: number | null;
  warehouse_id: number;
  carrier: string;
  tracking_code: string;
  status: string;
  freight_cost_usd: number;
  weight_kg: number;
  dispatched_at: string | null;
  expected_arrival: string;
  delivered_at: string | null;
  notes: string | null;
  created_at: string;
  events: ShipmentEvent[];
}
