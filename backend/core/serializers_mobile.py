"""Serializers for mobile API endpoints."""
from rest_framework import serializers
from .models import Company, CompanyValueSnapshot, CompanyBadge, BrandMapping
from .serializers import OverallGradeFields, published_badges, published_snapshots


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
    value_snapshots = serializers.SerializerMethodField()

    def get_value_snapshots(self, obj):
        return MobileValueSnapshotSerializer(published_snapshots(obj), many=True).data
    badges = serializers.SerializerMethodField()

    def get_badges(self, obj):
        return MobileBadgeSerializer(published_badges(obj), many=True).data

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
