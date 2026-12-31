from rest_framework import serializers
from .models import Claim, Deal, Company, CompanyScore, CompanyBadge, CompanyValueSnapshot, Value, ScoringRule, UserValueWeight, Product


class CompanyScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyScore
        fields = '__all__'


class CompanyBadgeSerializer(serializers.ModelSerializer):
    type = serializers.CharField(source='badge_type')

    class Meta:
        model = CompanyBadge
        fields = ['label', 'type', 'priority']


class CompanyValueSnapshotSerializer(serializers.ModelSerializer):
    value_slug = serializers.SlugField(source='value.slug', read_only=True)
    value_name = serializers.CharField(source='value.name', read_only=True)

    class Meta:
        model = CompanyValueSnapshot
        fields = ['value_slug', 'value_name', 'score', 'grade',
                  'highlight_on_card', 'highlight_priority',
                  'display_text', 'display_icon', 'claim_uris', 'computed_at']


class ClaimSerializer(serializers.ModelSerializer):
    class Meta:
        model = Claim
        fields = ['uri', 'subject', 'claim_type', 'amt', 'unit', 'label',
                  'effective_date', 'source_uri', 'how_known', 'statement',
                  'created_at']


def published_snapshots(company):
    """A company's findings on published values (Value.is_published); uses prefetched snapshots and values."""
    return [s for s in company.value_snapshots.all() if s.value.is_published]


def published_badges(company):
    """Badges not tied to an unpublished value."""
    return [b for b in company.badges.all() if b.value is None or b.value.is_published]


class OverallGradeFields(serializers.Serializer):
    """Overall grade fields from core/grading.py, read once per response (not once per company)."""
    overall_grade = serializers.SerializerMethodField(help_text="Overall grade on the curve in its category (core/grading.py)")
    overall_grade_plain = serializers.SerializerMethodField(help_text="Overall grade with the curve off")
    category_peers = serializers.SerializerMethodField(help_text="Graded companies in its category, itself included")
    grade_from = serializers.SerializerMethodField(help_text="Id of the owner whose grade this is, when the company has too few findings of its own")

    def _grades(self, obj):
        if not hasattr(self.root, '_all_grades'):
            from .grading import all_grades
            self.root._all_grades = all_grades()
        return self.root._all_grades.get(obj.id) or {}

    def get_overall_grade(self, obj):
        return self._grades(obj).get('grade')

    def get_overall_grade_plain(self, obj):
        return self._grades(obj).get('plain')

    def get_category_peers(self, obj):
        return self._grades(obj).get('peers')

    def get_grade_from(self, obj):
        return self._grades(obj).get('owner')


class CompanySerializer(OverallGradeFields, serializers.ModelSerializer):
    scores = CompanyScoreSerializer(many=True, read_only=True)
    badges = serializers.SerializerMethodField()
    value_snapshots = serializers.SerializerMethodField()

    def get_badges(self, obj):
        return CompanyBadgeSerializer(published_badges(obj), many=True).data

    def get_value_snapshots(self, obj):
        return CompanyValueSnapshotSerializer(published_snapshots(obj), many=True).data

    class Meta:
        model = Company
        fields = '__all__'


class ValueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Value
        fields = ['slug', 'name', 'description', 'value_type',
                  'is_fixed', 'is_disqualifying', 'min_weight',
                  'display_group', 'display_group_order', 'area',
                  'card_display_template', 'card_icon']


class UserValueWeightSerializer(serializers.ModelSerializer):
    value_slug = serializers.SlugField(source='value.slug', read_only=True)
    value_name = serializers.CharField(source='value.name', read_only=True)

    class Meta:
        model = UserValueWeight
        fields = ['id', 'value_slug', 'value_name', 'weight']


class ProductSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.name', read_only=True)
    company_ticker = serializers.CharField(source='company.ticker', read_only=True)
    company_id = serializers.IntegerField(source='company.id', read_only=True,
        help_text="For linking to /company/<id> when the company has no ticker")
    image_credit = serializers.SerializerMethodField(
        help_text="Author, license and source page of a freely licensed photo (Wikimedia Commons), or null")

    def get_image_credit(self, obj):
        photo = (obj.attributes or {}).get('commons_photo')
        if not photo or photo.get('thumb') != obj.image_url:
            return None
        return {k: photo.get(k, '') for k in ('author', 'license', 'license_url', 'page')}

    class Meta:
        model = Product
        fields = ['id', 'name', 'brand_name', 'category', 'typical_price',
                  'barcode', 'product_type', 'image_url', 'image_credit', 'company_name', 'company_ticker',
                  'company_id']


class DealSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.name', read_only=True, default=None)
    company_ticker = serializers.CharField(source='company.ticker', read_only=True, default=None)
    store_ticker = serializers.CharField(source='store.ticker', read_only=True, default=None)
    labels = serializers.SerializerMethodField(help_text="The store's own labels for the item, e.g. Women-Owned")

    def get_labels(self, obj):
        return (obj.attributes or {}).get('labels', [])

    class Meta:
        model = Deal
        fields = ['id', 'title', 'brand_name', 'company_name', 'company_ticker', 'store_name', 'store_ticker',
                  'category', 'price', 'regular_price', 'currency', 'url', 'affiliate_url', 'image_url',
                  'starts_at', 'ends_at', 'source', 'labels', 'last_seen_at']
