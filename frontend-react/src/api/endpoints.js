/**
 * src/api/endpoints.js
 * ---------------------------------------------------------------------------
 * The complete API surface, mirroring the legacy js/api.js endpoint-for-endpoint.
 * Same URLs, same payload keys, same response handling — the Flask backend is
 * the source of truth and is not modified.
 */
import { apiRequest, apiUpload } from './client.js';

export const API = {
  // Auth — single unified login for ALL account types (admin / restaurant user / customer)
  login: (username, password) => apiRequest('/auth/login', { method: 'POST', body: { username, password } }),
  customerRegister: (payload) => apiRequest('/auth/customer/register', { method: 'POST', body: payload }),
  logout: () => apiRequest('/auth/logout', { method: 'POST' }),
  me: () => apiRequest('/auth/me'),
  getPreferences: () => apiRequest('/auth/preferences'),
  savePreferences: (payload) => apiRequest('/auth/preferences', { method: 'POST', body: payload }),
  // Google Sign-In for customers (ID token from Google Sign-In frontend)
  googleLogin: (idToken) => apiRequest('/auth/google', { method: 'POST', body: { id_token: idToken } }),
  getGooglePasswordSetup: () => apiRequest('/auth/google/password-setup'),
  completeGooglePasswordSetup: (payload) => apiRequest('/auth/google/password-setup', { method: 'POST', body: payload }),

  // Restaurants
  listRestaurants: () => apiRequest('/restaurants'),
  searchRestaurants: (q) => apiRequest(`/restaurants/search?q=${encodeURIComponent(q || '')}`),
  getRestaurant: (id) => apiRequest(`/restaurants/${id}`),
  createRestaurant: (payload) => apiRequest('/restaurants', { method: 'POST', body: payload }),
  restaurantDashboardStats: (restaurantId) => apiRequest(`/restaurants/${restaurantId}/dashboard-stats`),
  // Customers of THIS restaurant only (server-enforced scope, any restaurant user)
  restaurantCustomers: (restaurantId) => apiRequest(`/restaurants/${restaurantId}/customers`),

  // Branches
  listBranches: (restaurantId) => apiRequest(`/branches/restaurant/${restaurantId}`),
  createBranch: (payload) => apiRequest('/branches', { method: 'POST', body: payload }),
  updateBranch: (branchId, payload) => apiRequest(`/branches/${branchId}`, { method: 'PUT', body: payload }),

  // Categories
  listCategories: (restaurantId) => apiRequest(`/categories/restaurant/${restaurantId}`),
  createCategory: (payload) => apiRequest('/categories', { method: 'POST', body: payload }),
  updateCategory: (categoryId, payload) => apiRequest(`/categories/${categoryId}`, { method: 'PUT', body: payload }),
  deleteCategory: (categoryId) => apiRequest(`/categories/${categoryId}`, { method: 'DELETE' }),
  setCategoryAvailability: (categoryId, payload) => apiRequest(`/categories/${categoryId}/availability`, { method: 'POST', body: payload }),
  getCategoryAvailability: (categoryId) => apiRequest(`/categories/${categoryId}/availability`),

  // Items
  listItems: (restaurantId) => apiRequest(`/items/restaurant/${restaurantId}`),
  createItem: (payload) => apiRequest('/items', { method: 'POST', body: payload }),
  updateItem: (itemId, payload) => apiRequest(`/items/${itemId}`, { method: 'PUT', body: payload }),
  deleteItem: (itemId) => apiRequest(`/items/${itemId}`, { method: 'DELETE' }),
  uploadItemImage: (itemId, formData) => apiUpload(`/items/${itemId}/upload`, formData),
  getBranchItems: (branchId) => apiRequest(`/items/branch/${branchId}/items`),
  setItemAvailability: (itemId, payload) => apiRequest(`/items/${itemId}/availability`, { method: 'POST', body: payload }),
  // Item option configuration (visibility, sizes, add-ons, note flag)
  getItemOptions: (itemId) => apiRequest(`/items/${itemId}/options`),
  updateItemOptions: (itemId, payload) => apiRequest(`/items/${itemId}/options`, { method: 'PUT', body: payload }),

  // Reusable size library (restaurant-owned, bilingual)
  listSizes: (restaurantId) => apiRequest(`/sizes/restaurant/${restaurantId}`),
  createSize: (payload) => apiRequest('/sizes', { method: 'POST', body: payload }),
  updateSize: (sizeId, payload) => apiRequest(`/sizes/${sizeId}`, { method: 'PUT', body: payload }),
  deleteSize: (sizeId) => apiRequest(`/sizes/${sizeId}`, { method: 'DELETE' }),

  // Reusable add-on library (restaurant-owned, bilingual, generic)
  listAddOns: (restaurantId) => apiRequest(`/addons/restaurant/${restaurantId}`),
  createAddOn: (payload) => apiRequest('/addons', { method: 'POST', body: payload }),
  updateAddOn: (addOnId, payload) => apiRequest(`/addons/${addOnId}`, { method: 'PUT', body: payload }),
  deleteAddOn: (addOnId) => apiRequest(`/addons/${addOnId}`, { method: 'DELETE' }),

  // Info
  getInfo: (restaurantId) => apiRequest(`/info/restaurant/${restaurantId}`),
  getBranchInfo: (restaurantId, branchId) => apiRequest(`/info/restaurant/${restaurantId}/branch/${branchId}`),
  updateInfo: (restaurantId, payload) => apiRequest(`/info/restaurant/${restaurantId}`, { method: 'POST', body: payload }),

  // VAT
  getVat: (restaurantId) => apiRequest(`/vat/restaurant/${restaurantId}`),
  updateVat: (restaurantId, payload) => apiRequest(`/vat/restaurant/${restaurantId}`, { method: 'POST', body: payload }),

  // Users (restaurant)
  listUsers: (restaurantId) => apiRequest(`/users/restaurant/${restaurantId}`),
  listPrimaryUsers: (restaurantId) => apiRequest(`/users/restaurant/${restaurantId}/primary-users`),
  listBranchUsers: (restaurantId) => apiRequest(`/users/restaurant/${restaurantId}/branch-users`),
  createUser: (payload) => apiRequest('/users', { method: 'POST', body: payload }),
  updateUser: (userId, payload) => apiRequest(`/users/${userId}`, { method: 'PUT', body: payload }),
  resetUserPassword: (userId, payload) => apiRequest(`/users/${userId}/reset-password`, { method: 'POST', body: payload }),
  deleteUser: (userId) => apiRequest(`/users/${userId}`, { method: 'DELETE' }),
  changeMyPassword: (payload) => apiRequest('/users/me/password', { method: 'POST', body: payload }),

  // Admin
  adminStats: () => apiRequest('/admin/dashboard/stats'),
  listAdmins: () => apiRequest('/admin/admins'),
  createAdmin: (payload) => apiRequest('/admin/admins', { method: 'POST', body: payload }),
  adminListRestaurants: () => apiRequest('/admin/restaurants'),
  adminRestaurantDetails: (restaurantId) => apiRequest(`/admin/restaurants/${restaurantId}`),
  adminUpdateRestaurant: (restaurantId, payload) => apiRequest(`/admin/restaurants/${restaurantId}`, { method: 'PUT', body: payload }),
  adminUpdateRestaurantDetails: (restaurantId, payload) => apiRequest(`/admin/restaurants/${restaurantId}`, { method: 'POST', body: payload }),
  adminCreateRestaurantUser: (restaurantId, payload) => apiRequest(`/admin/restaurants/${restaurantId}/users`, { method: 'POST', body: payload }),
  adminListUsers: () => apiRequest('/admin/users'),
  adminDeleteUser: (userId) => apiRequest(`/admin/users/${userId}`, { method: 'DELETE' }),
  adminListOrders: () => apiRequest('/admin/orders'),
  adminCustomers: () => apiRequest('/admin/customers'),
  changeAdminPassword: (payload) => apiRequest('/admin/me/password', { method: 'POST', body: payload }),
  resetAdminPassword: (adminId, payload) => apiRequest(`/admin/admins/${adminId}/reset-password`, { method: 'POST', body: payload }),
  adminDeleteRestaurant: (restaurantId) => apiRequest(`/admin/restaurants/${restaurantId}`, { method: 'DELETE' }),
  adminRestaurantHistory: () => apiRequest('/admin/restaurants/history'),
  adminRestaurantHistoryDetails: (restaurantId) => apiRequest(`/admin/restaurants/history/${restaurantId}`),
  adminRestaurantCompletedOrders: (restaurantId) => apiRequest(`/admin/restaurants/${restaurantId}/completed-orders`),

  // Public menu
  getBranchMenu: (restaurantId, branchId) => apiRequest(`/menu/restaurant/${restaurantId}/branch/${branchId}`),
  // Branch-user menu preview (backend-verified BRANCH_USER + branch ownership)
  getBranchMenuPreview: (restaurantId, branchId) => apiRequest(`/menu/preview/restaurant/${restaurantId}/branch/${branchId}`),
  getAbout: (restaurantId) => apiRequest(`/about/restaurant/${restaurantId}`),
  getAboutBranch: (branchId) => apiRequest(`/about/branch/${branchId}`),
  getTables: (branchId) => apiRequest(`/tables/branch/${branchId}`),
  createTable: (payload) => apiRequest('/tables', { method: 'POST', body: payload }),
  getTableConfig: (branchId) => apiRequest(`/tables/branch/${branchId}/config`),
  configureTables: (branchId, payload) => apiRequest(`/tables/branch/${branchId}/configure`, { method: 'POST', body: payload }),
  getBranchInventory: (branchId) => apiRequest(`/tables/branch/${branchId}/inventory`),
  reserveResource: (tableId) => apiRequest(`/tables/${tableId}/reserve`, { method: 'POST' }),
  releaseResource: (tableId) => apiRequest(`/tables/${tableId}/release`, { method: 'POST' }),

  // Orders
  createOrder: (payload) => apiRequest('/orders', { method: 'POST', body: payload }),
  restaurantOrders: (restaurantId) => apiRequest(`/orders/restaurant/${restaurantId}`),
  getOrder: (orderId) => apiRequest(`/orders/${orderId}`),
  updateOrderStatus: (orderId, payload) => apiRequest(`/orders/${orderId}/status`, { method: 'POST', body: payload }),
  completeOrder: (orderId) => apiRequest(`/orders/${orderId}/complete`, { method: 'POST' }),
  pendingOrderCount: (restaurantId) => apiRequest(`/orders/pending-count/${restaurantId}`),
  customerCurrentOrder: () => apiRequest('/orders/customer/current'),
  customerOrder: (orderId) => apiRequest(`/orders/customer/current/${orderId}`),
  customerHistory: () => apiRequest('/orders/customer/history'),

  // Customer profile
  customerProfile: () => apiRequest('/customer/profile'),
  updateCustomerProfile: (payload) => apiRequest('/customer/profile', { method: 'PUT', body: payload }),

  // Customer session management
  customerActiveSession: () => apiRequest('/auth/customer/active-session'),
  customerCreateSession: (payload) => apiRequest('/auth/customer/session', { method: 'POST', body: payload }),
  customerCompleteSession: () => apiRequest('/auth/customer/session/complete', { method: 'POST' })
};

export default API;

