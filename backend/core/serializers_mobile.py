"""Serializers for mobile API endpoints."""
from rest_framework import serializers
from .models import Company, CompanyValueSnapshot, CompanyBadge, BrandMapping
from .serializers import OverallGradeFields


class MobileValueSnapshotSerializer(serializers.ModelSerializer):
    value_slug = serializers.SlugField(source='value.slug', read_only=True)
    value_name = serializers.CharField(source='value.name', read_only=True)

    class Meta:
        model = CompanyValueSnapshot
        fields = ['value_slug', 'value_name', 'score', 'grade',
                  'display_text', 'display_icon', 'claim_uris', 'computed_at']


class MobileBadgeSerializer(serializers.ModelSerializer):
    type = serializers.CharField(source='badge_type')

    class Meta:
        model = CompanyBadge
        fields = ['label', 'type', 'priority']


class MobileCompanySerializer(OverallGradeFields, serializers.ModelSerializer):
    value_snapshots = MobileValueSnapshotSerializer(many=True, read_only=True)
    badges = MobileBadgeSerializer(many=True, read_only=True)

    class Meta:
        model = Company
        fields = ['id', 'uri', 'ticker', 'name', 'sector', 'category',
                  'value_snapshots', 'badges', 'overall_grade', 'overall_grade_plain', 'category_peers', 'grade_from']


class BrandMappingSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.name', read_only=True)
    company_ticker = serializers.CharField(source='company.ticker', read_only=True)

    class Meta:
        model = BrandMapping
        fields = ['brand_name', 'company_name', 'company_ticker',
                  'source', 'confidence', 'role']
