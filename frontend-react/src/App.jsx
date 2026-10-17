/**
 * src/App.jsx — application routes.
 * The React SPA is the ONLY frontend; unknown paths render NotFoundPage.
 */
import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from './context/AuthContext.jsx';
import { homeHrefFor, RedirectIfAuthenticated, RequireRole } from './routes/guards.jsx';
import LoginPage from './pages/LoginPage.jsx';
import RegisterPage from './pages/RegisterPage.jsx';
import AdminLayout from './pages/admin/AdminLayout.jsx';
import AdminDashboardPage from './pages/admin/AdminDashboardPage.jsx';
import AdminRestaurantsPage from './pages/admin/AdminRestaurantsPage.jsx';
import AdminAddRestaurantPage from './pages/admin/AdminAddRestaurantPage.jsx';
import AdminRestaurantDetailsPage from './pages/admin/AdminRestaurantDetailsPage.jsx';
import AdminRestaurantUserPage from './pages/admin/AdminRestaurantUserPage.jsx';
import AdminRestaurantDeletePage from './pages/admin/AdminRestaurantDeletePage.jsx';
import AdminRestaurantHistoryPage from './pages/admin/AdminRestaurantHistoryPage.jsx';
import AdminRestaurantHistoryDetailsPage from './pages/admin/AdminRestaurantHistoryDetailsPage.jsx';
import AdminCustomersPage from './pages/admin/AdminCustomersPage.jsx';
import AdminAdminsPage from './pages/admin/AdminAdminsPage.jsx';
import AdminAddAdminPage from './pages/admin/AdminAddAdminPage.jsx';
import AdminUsersPage from './pages/admin/AdminUsersPage.jsx';
import AdminOrdersPage from './pages/admin/AdminOrdersPage.jsx';
import AdminInfoPage from './pages/admin/AdminInfoPage.jsx';
import RestaurantLayout, { RestaurantHome } from './pages/restaurant/RestaurantLayout.jsx';
import MenuManagementPage from './pages/restaurant/MenuManagementPage.jsx';
import BranchManagementPage from './pages/restaurant/BranchManagementPage.jsx';
import RestaurantUsersPage from './pages/restaurant/RestaurantUsersPage.jsx';
import BranchUsersPage from './pages/branch/BranchUsersPage.jsx';
import UserInfoPage from './pages/restaurant/UserInfoPage.jsx';
import RestaurantInfoPage from './pages/restaurant/RestaurantInfoPage.jsx';
import RestaurantOrdersPage from './pages/restaurant/RestaurantOrdersPage.jsx';
import BranchLayout, { BranchHome } from './pages/branch/BranchLayout.jsx';
import BranchOrdersPage from './pages/branch/BranchOrdersPage.jsx';
import BranchAvailabilityPage from './pages/branch/BranchAvailabilityPage.jsx';
import TablesPage from './pages/branch/TablesPage.jsx';
import BranchMenuPreviewPage from './pages/branch/BranchMenuPreviewPage.jsx';
import CustomerLayout from './pages/customer/CustomerLayout.jsx';
import RestaurantSelectPage from './pages/customer/RestaurantSelectPage.jsx';
import BranchSelectPage from './pages/customer/BranchSelectPage.jsx';
import ResourceSelectPage from './pages/customer/ResourceSelectPage.jsx';
import CustomerMenuPage from './pages/customer/CustomerMenuPage.jsx';
import CartPage from './pages/customer/CartPage.jsx';
import OrderSuccessPage from './pages/customer/OrderSuccessPage.jsx';
import CustomerOrdersPage from './pages/customer/CustomerOrdersPage.jsx';
import GooglePasswordSetupPage from './pages/customer/GooglePasswordSetupPage.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';

const isPrimary = (u) => u.user_type === 'restaurant_user' && u.role === 'PRIMARY_USER';
const isBranch = (u) => u.user_type === 'restaurant_user' && u.role === 'BRANCH_USER';
const isCustomer = (u) => u.user_type === 'customer';

function RootRedirect() {
  const { status, user } = useAuth();
  if (status === 'checking') return null;
  if (user) return <Navigate to={homeHrefFor(user)} replace />;
  return <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<RootRedirect />} />
      <Route path="/login" element={<RedirectIfAuthenticated><LoginPage /></RedirectIfAuthenticated>} />
      <Route path="/register" element={<RedirectIfAuthenticated><RegisterPage /></RedirectIfAuthenticated>} />
      <Route path="/customer/password-setup" element={<GooglePasswordSetupPage />} />

      {/* Admin panel — full SPA with nested routes */}
      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<AdminDashboardPage />} />
        <Route path="restaurants" element={<AdminRestaurantsPage />} />
        <Route path="restaurants/add" element={<AdminAddRestaurantPage />} />
        <Route path="restaurants/:id" element={<AdminRestaurantDetailsPage />} />
        <Route path="restaurants/:id/add-user" element={<AdminRestaurantUserPage />} />
        <Route path="restaurants/:id/delete" element={<AdminRestaurantDeletePage />} />
        <Route path="history" element={<AdminRestaurantHistoryPage />} />
        <Route path="history/:id" element={<AdminRestaurantHistoryDetailsPage />} />
        <Route path="customers" element={<AdminCustomersPage />} />
        <Route path="admins" element={<AdminAdminsPage />} />
        <Route path="admins/add" element={<AdminAddAdminPage />} />
        <Route path="users" element={<AdminUsersPage />} />
        <Route path="orders" element={<AdminOrdersPage />} />
        <Route path="info" element={<AdminInfoPage />} />
      </Route>

      {/* Restaurant panel (PRIMARY_USER) */}
      <Route path="/restaurant" element={<RequireRole roles={[isPrimary]}><RestaurantLayout /></RequireRole>}>
        <Route index element={<RestaurantHome />} />
        <Route path="menu" element={<MenuManagementPage />} />
        <Route path="branches" element={<BranchManagementPage />} />
        <Route path="users" element={<RestaurantUsersPage />} />
        <Route path="branch-users" element={<BranchUsersPage />} />
        <Route path="customers" element={<AdminCustomersPage restaurantScoped />} />
        <Route path="account" element={<UserInfoPage />} />
        <Route path="info" element={<RestaurantInfoPage />} />
        <Route path="orders" element={<RestaurantOrdersPage />} />
      </Route>

      {/* Branch panel (BRANCH_USER) */}
      <Route path="/branch" element={<RequireRole roles={[isBranch]}><BranchLayout /></RequireRole>}>
        <Route index element={<BranchHome />} />
        <Route path="orders/:filter" element={<BranchOrdersPage />} />
        <Route path="orders" element={<Navigate to="/branch/orders/new" replace />} />
        <Route path="availability" element={<BranchAvailabilityPage />} />
        <Route path="tables" element={<TablesPage />} />
        <Route path="menu-preview" element={<BranchMenuPreviewPage />} />
        <Route path="account" element={<UserInfoPage />} />
      </Route>

      {/* Customer ordering journey */}
      <Route path="/customer" element={<RequireRole roles={[isCustomer]}><CustomerLayout /></RequireRole>}>
        <Route index element={<RestaurantSelectPage />} />
        <Route path="branches" element={<BranchSelectPage />} />
        <Route path="resources" element={<ResourceSelectPage />} />
        <Route path="menu" element={<CustomerMenuPage />} />
        <Route path="cart" element={<CartPage />} />
        <Route path="order-success" element={<OrderSuccessPage />} />
        <Route path="orders" element={<CustomerOrdersPage />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
