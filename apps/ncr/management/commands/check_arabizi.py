from django.core.management.base import BaseCommand, CommandError
from apps.ncr.models import NCR, NCRStage
from apps.accounts.models import User
from apps.workflow.models import WorkflowStage
from django.db import models
import re


# Common Arabizi → Arabic mapping
ARABIZI_MAP = {
    '2': 'ء', '3': 'ع', '3a': 'ع', '7': 'ح', '5': 'خ', '7a': 'ح',
    '6': 'ط', '8': 'ق', '9': 'ص', '9a': 'ص', '4': 'ذ', '4a': 'ذ',
    '2a': 'أ', '2e': 'ئ', '2o': 'ؤ',
    # Common short words
    'ana': 'أنا', 'enta': 'أنت', 'enti': 'أنت', 'ehna': 'نحن',
    'homma': 'هم', 'howa': 'هو', 'heya': 'هي',
    'mosh': 'مش', 'msh': 'مش', '3ashan': 'عشان', '3shan': 'عشان',
    '3ala': 'على', '3al': 'على', '3la': 'على',
    'fe': 'في', 'fy': 'في',
    'men': 'من', 'mn': 'من',
    '3la': 'على', 'kda': 'كده', 'kida': 'كده',
    'kaman': 'كمان', 'awy': 'أوي', 'awy': 'أوي',
    'bas': 'بس', 'bs': 'بس',
    'da': 'ده', 'di': 'دي', 'de': 'دي',
    'elo': 'عليه', 'aleh': 'عليه',
    'kolo': 'كله', 'kol': 'كل',
    '3amal': 'عمل', '3mel': 'عمل',
    'shwaya': 'شوية', 'shwya': 'شوية',
    'haga': 'حاجة', '7aga': 'حاجة',
    'kalam': 'كلام', 'klam': 'كلام',
    'm3aya': 'معايا', 'm3a': 'مع',
    '3ady': 'عادي', '3aady': 'عادي',
    'tamam': 'تمام', 'tmam': 'تمام',
    'mazbot': 'مظبوط', 'mazbwt': 'مظبوط',
    'sa7': 'صح', 'sah': 'صح',
    'shabab': 'شباب', 'shbab': 'شباب',
    'alf': 'ألف', 'alfin': 'ألفين',
    'kwayes': 'كويس', 'kwayes': 'كويس',
    'm4': 'مش', 'ma4': 'مش',
    'mo4kla': 'مشكلة', 'moshkela': 'مشكلة',
    '4okran': 'شكراً', 'shokran': 'شكراً',
    '4waya': 'شوية', '4wya': 'شوية',
    '4a4a': 'ش ش',
    'n4Allah': 'إن شاء الله',
}

# Pattern: contains both Arabic (Unicode 0600-06FF) and English letters
# OR contains digits that are used in Arabizi (excluding NCR numbers and pure English)
def is_arabizi(text):
    if not text:
        return False
    # Skip NCR number patterns like "NCR-12345"
    if re.match(r'^(NCR|NC|Ncr)[-_]?\d+$', text.strip()):
        return False
    # Skip pure numbers
    if text.strip().isdigit():
        return False
    has_arabic = bool(re.search(r'[\u0600-\u06FF]', text))
    has_english = bool(re.search(r'[a-zA-Z]', text))
    has_digit_culture = bool(re.search(r'[2-9]', text))
    # Mixed Arabic + English letters
    if has_arabic and has_english:
        return True
    # English letters + culture digits (Arabizi) and contains known Arabizi keyword
    if has_english and has_digit_culture and len(text) > 3:
        arabizi_keywords = ['3ashan', '3shan', '7aga', 'kda', 'awy', '3ady',
                            'sa7', 'sah', 'm4', '4okran', 'shokran', '3ala',
                            '3la', 'kaman', 'ba3d', '7ata', '7ader', '3amal',
                            'shwaya', '4waya', 'haga', 'mesh', 'mosh']
        for kw in arabizi_keywords:
            if kw in text.lower():
                return True
    return False


def simple_arabizi_to_arabic(text):
    if not text:
        return text
    lower = text.lower()
    result = lower
    # Sort by length descending to match longer patterns first
    sorted_map = sorted(ARABIZI_MAP.items(), key=lambda x: -len(x[0]))
    for eng, ara in sorted_map:
        result = result.replace(eng, ara)
    # Preserve some capitalization
    return result


FIELDS_TO_SCAN = [
    ('NCR', 'ncr_number'),
    ('NCR', 'old_number'),
    ('NCR', 'project_name'),
    ('NCR', 'description'),
    ('NCRStage', 'remarks'),
    ('WorkflowStage', 'name'),
    ('WorkflowStage', 'name_ar'),
    ('User', 'username'),
    ('User', 'first_name'),
    ('User', 'last_name'),
    ('User', 'department'),
]


class Command(BaseCommand):
    help = 'Scan database for Arabic words written with English letters (Arabizi) and optionally fix them'

    def add_arguments(self, parser):
        parser.add_argument('--fix', action='store_true', help='Attempt to fix Arabizi text to Arabic')
        parser.add_argument('--dry-run', action='store_true', help='Show what would be changed without changing')

    def handle(self, *args, **options):
        fix = options.get('fix')
        dry_run = options.get('dry_run')

        models_map = {
            'NCR': NCR,
            'NCRStage': NCRStage,
            'WorkflowStage': WorkflowStage,
            'User': User,
        }

        found = []
        changes = []

        for model_name, field in FIELDS_TO_SCAN:
            model = models_map.get(model_name)
            if not model:
                continue
            qs = model.objects.all()
            for obj in qs:
                val = getattr(obj, field, None)
                if not val or not isinstance(val, str):
                    continue
                if is_arabizi(val):
                    found.append((model_name, field, obj.pk, val))
                    fixed = simple_arabizi_to_arabic(val)
                    if fixed != val:
                        changes.append((model_name, field, obj.pk, val, fixed))

        total_scanned = sum(
            models_map[m].objects.count() for m, _ in FIELDS_TO_SCAN
        )
        self.stdout.write(self.style.MIGRATE_HEADING('\n=== ARABIZI SCAN REPORT ==='))
        self.stdout.write(f'Scanned {total_scanned} records across {len(set(f for f, _ in FIELDS_TO_SCAN))} models')
        self.stdout.write(f'Records with potential Arabizi: {len(found)}')
        self.stdout.write(f'Records with fixable content: {len(changes)}')

        if found:
            self.stdout.write('\n--- Matches ---')
            for model_name, field, pk, val in found:
                self.stdout.write(f'  [{model_name}] ID={pk}.{field}: "{val[:80]}..."')

        if changes and (fix or dry_run):
            self.stdout.write('\n--- Proposed Changes ---')
            for model_name, field, pk, old, new in changes:
                if dry_run:
                    self.stdout.write(self.style.WARNING(f'  WOULD FIX [{model_name}] ID={pk}.{field}:'))
                    self.stdout.write(f'    From: "{old[:60]}"')
                    self.stdout.write(f'    To:   "{new[:60]}"')
                else:
                    model = models_map[model_name]
                    obj = model.objects.get(pk=pk)
                    setattr(obj, field, new)
                    obj.save(update_fields=[field])
                    self.stdout.write(self.style.SUCCESS(f'  FIXED [{model_name}] ID={pk}.{field}'))
                    self.stdout.write(f'    "{old[:60]}" → "{new[:60]}"')

        if not found:
            self.stdout.write(self.style.SUCCESS('\nNo Arabizi found. All text fields are clean!'))
        else:
            action = 'dry-run' if dry_run else ('fixed' if fix else 'report only')
            self.stdout.write(f'\nAction: {action}')
            if fix and not dry_run:
                self.stdout.write(self.style.SUCCESS(f'Fixed {len(changes)} field(s)'))
