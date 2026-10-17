#!/bin/bash
# End-to-end admin dashboard verification (no secrets printed)
BASE="http://localhost:5000"
LOG=backend/_flow_result.txt
> "$LOG"

echo "LOGIN mohamed" >> "$LOG"
CODE=$(curl -s -c admin_flow.txt -o /dev/null -w "%{http_code}" -X POST "$BASE/api/auth/login" -H 'Content-Type: application/json' -d '{"username":"mohamed","password":"CHANGE-ME"}')
echo "login_code=$CODE" >> "$LOG"

echo "STATS" >> "$LOG"
curl -s -b admin_flow.txt "$BASE/api/admin/dashboard/stats" >> "$LOG"
echo "" >> "$LOG"

echo "CREATE RESTAURANT" >> "$LOG"
curl -s -b admin_flow.txt -X POST "$BASE/api/restaurants" -H 'Content-Type: application/json' -d '{"restaurant_name":"Pizza House","username":"pizza_primary","password":"primary123","address":"123 Main St","phone":"01000000001","vat_percentage":14}' >> "$LOG"
echo "" >> "$LOG"

echo "LIST RESTAURANTS" >> "$LOG"
curl -s -b admin_flow.txt "$BASE/api/admin/restaurants" >> "$LOG"
echo "" >> "$LOG"

echo "STATS AFTER CREATE" >> "$LOG"
curl -s -b admin_flow.txt "$BASE/api/admin/dashboard/stats" >> "$LOG"
echo "" >> "$LOG"

echo "RESTAURANT DETAIL" >> "$LOG"
curl -s -b admin_flow.txt "$BASE/api/admin/restaurants/1" >> "$LOG"
echo "" >> "$LOG"

echo "ADD BRANCH USER (need branch id first - create via primary user flow)" >> "$LOG"
# restaurant already has 1 branch? No - need branches. Let's create branch as the restaurant user later.
# Test admin create primary user
curl -s -b admin_flow.txt -X POST "$BASE/api/admin/restaurants/1/users" -H 'Content-Type: application/json' -d '{"username":"pizza_primary2","password":"primary123","role":"PRIMARY_USER"}' >> "$LOG"
echo "" >> "$LOG"

echo "INVALID BRANCH CHECK (branch_id 999 not in restaurant 1)" >> "$LOG"
curl -s -b admin_flow.txt -X POST "$BASE/api/admin/restaurants/1/users" -H 'Content-Type: application/json' -d '{"username":"badbranch","password":"branch123","role":"BRANCH_USER","branch_id":999}' >> "$LOG"
echo "" >> "$LOG"

echo "ADMINS LIST" >> "$LOG"
curl -s -b admin_flow.txt "$BASE/api/admin/admins" >> "$LOG"
echo "" >> "$LOG"

echo "CREATE ADMIN" >> "$LOG"
curl -s -b admin_flow.txt -X POST "$BASE/api/admin/admins" -H 'Content-Type: application/json' -d '{"username":"testadmin1","password":"admin123"}' >> "$LOG"
echo "" >> "$LOG"

echo "USERS LIST" >> "$LOG"
curl -s -b admin_flow.txt "$BASE/api/admin/users" >> "$LOG"
echo "" >> "$LOG"

echo "FINAL STATS" >> "$LOG"
curl -s -b admin_flow.txt "$BASE/api/admin/dashboard/stats" >> "$LOG"
echo "" >> "$LOG"

echo "UNAUTHORIZED CHECK (customer hitting admin)" >> "$LOG"
CODE2=$(curl -s -c cust2.txt -o /dev/null -w "%{http_code}" -X POST "$BASE/api/auth/customer/login" -H 'Content-Type: application/json' -d '{"identifier":"testuser1","password":"test123456"}')
echo "customer_login=$CODE2" >> "$LOG"
CODE3=$(curl -s -b cust2.txt -o /dev/null -w "%{http_code}" "$BASE/api/admin/dashboard/stats")
echo "customer_admin_api=$CODE3" >> "$LOG"

rm -f admin_flow.txt cust2.txt
