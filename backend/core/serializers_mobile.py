"""Serializers for mobile API endpoints."""
from rest_framework import serializers
from .models import Company, CompanyValueSnapshot, CompanyBadge, BrandMapping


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


class MobileCompanySerializer(serializers.ModelSerializer):
    value_snapshots = MobileValueSnapshotSerializer(many=True, read_only=True)
    badges = MobileBadgeSerializer(many=True, read_only=True)
    overall_grade = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = ['id', 'uri', 'ticker', 'name', 'sector',
                  'value_snapshots', 'badges', 'overall_grade']

    def get_overall_grade(self, obj):
        return compute_overall_grade_server(obj)


class BrandMappingSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.name', read_only=True)
    company_ticker = serializers.CharField(source='company.ticker', read_only=True)

    class Meta:
        model = BrandMapping
        fields = ['brand_name', 'company_name', 'company_ticker',
                  'source', 'confidence', 'role']


def compute_overall_grade_server(company):
    """Overall grade on the curve, the same one both sites show (core/grading.py)."""
    from .grading import company_grade
    return company_grade(company)
