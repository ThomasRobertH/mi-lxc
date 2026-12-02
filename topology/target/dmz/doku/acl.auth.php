# Default: Deny everything to everyone (except superusers/@admin)
*                   @ALL        0

# Public read access (including unauthenticated users)
start               @ALL        1
customer_service    @ALL        1
products:*          @ALL        1
sidebar             @ALL        1

# Sales group: Read/Write/Create/Upload/Delete on public pages & products namespace
start               @sales      16
customer_service    @sales      16
products:*          @sales      16

# DSI Blog: Read-only for staff(registered users), full admin rights for dsi
dsi_blog:*          @user      1
dsi_blog:*          @dsi        255
