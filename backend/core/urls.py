from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (CompanyViewSet, ValueViewSet, current_user, user_weights,
                     sectors_list, company_claims, vote_for_company, vote_leaderboard,
                     products_list, product_categories, deals_list, deal_categories)
from .views_shop import shop_data
from .views_mobile import barcode_scan, alternatives_for_company, brand_mappings_list, receipt_analyze

router = DefaultRouter()
router.register(r'companies', CompanyViewSet, basename='company')
router.register(r'values', ValueViewSet)

urlpatterns = [
    path('', include(router.urls)),
    # Sub-resources must come before the <path:ticker> detail route, which would otherwise swallow them
    path('companies/<path:ticker>/claims/', company_claims, name='company-claims'),
    path('companies/<path:ticker>/vote/', vote_for_company, name='company-vote'),
    # Override router's company detail route to use <path:ticker> to allow dots
    path('companies/<path:ticker>/', CompanyViewSet.as_view({'get': 'retrieve'}), name='company-detail'),
    path('me/', current_user, name='current-user'),
    path('me/weights/', user_weights, name='user-weights'),
    path('sectors/', sectors_list, name='sectors-list'),
    path('votes/leaderboard/', vote_leaderboard, name='vote-leaderboard'),
    # Mobile app endpoints
    path('scan/', barcode_scan, name='barcode-scan'),
    path('receipt/analyze/', receipt_analyze, name='receipt-analyze'),
    path('alternatives/<path:ticker>/', alternatives_for_company, name='alternatives'),
    path('brands/', brand_mappings_list, name='brand-mappings'),
    # Product endpoints
    path('products/', products_list, name='products-list'),
    path('products/categories/', product_categories, name='product-categories'),
    path('deals/', deals_list, name='deals-list'),
    path('deals/categories/', deal_categories, name='deal-categories'),
    # Shopping for a Better World page data
    path('shop/', shop_data, name='shop-data'),
]
