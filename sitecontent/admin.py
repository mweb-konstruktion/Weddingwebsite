from adminsortable2.admin import SortableAdminMixin
from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import path
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    ContactPerson,
    FAQItem,
    GiftsSection,
    HotelRecommendation,
    LocationCard,
    RSVPGuest,
    RSVPSubmission,
    SiteImage,
    StoryItem,
    TextBlock,
    TimelineStep,
    TravelInfoCard,
)


class SingletonAdminMixin:
    """Erlaubt nur einen Eintrag; Listenansicht springt direkt zum Bearbeiten."""

    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = self.model.objects.first()
        if obj:
            return redirect('admin:%s_%s_change' % (self.model._meta.app_label, self.model._meta.model_name), obj.pk)
        return super().changelist_view(request, extra_context)


class ThumbnailAdminMixin:
    """Zeigt eine kleine Bildvorschau in der Listenansicht."""

    image_field = 'image'

    def thumbnail(self, obj):
        image = getattr(obj, self.image_field, None)
        if not image:
            return "–"
        return format_html('<img src="{}" style="height:40px;border-radius:4px;" />', image.url)

    thumbnail.short_description = "Vorschau"


@admin.register(TextBlock)
class TextBlockAdmin(admin.ModelAdmin):
    list_display = ('label', 'key', 'group')
    list_filter = ('group',)
    search_fields = ('key', 'label', 'text_de', 'text_it')
    fieldsets = (
        (None, {'fields': ('key', 'label', 'group')}),
        ('Deutsch', {'fields': ('text_de',)}),
        ('Italiano', {'fields': ('text_it',)}),
    )


@admin.register(SiteImage)
class SiteImageAdmin(ThumbnailAdminMixin, admin.ModelAdmin):
    list_display = ('label', 'key', 'thumbnail')
    fieldsets = (
        (None, {'fields': ('key', 'label', 'image')}),
        ('Alt-Text', {'fields': ('alt_de', 'alt_it')}),
    )


@admin.register(GiftsSection)
class GiftsSectionAdmin(SingletonAdminMixin, admin.ModelAdmin):
    list_display = ('title_de',)
    fieldsets = (
        ('Deutsch', {'fields': ('title_de', 'text_de')}),
        ('Italiano', {'fields': ('title_it', 'text_it')}),
    )


@admin.register(LocationCard)
class LocationCardAdmin(SortableAdminMixin, ThumbnailAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'thumbnail')
    fieldsets = (
        (None, {'fields': ('icon', 'icon_image', 'name', 'address', 'map_embed_url', 'image')}),
        ('Deutsch', {'fields': ('title_de', 'description_de')}),
        ('Italiano', {'fields': ('title_it', 'description_it')}),
    )


@admin.register(TimelineStep)
class TimelineStepAdmin(SortableAdminMixin, ThumbnailAdminMixin, admin.ModelAdmin):
    image_field = 'icon_image'
    list_display = ('time', 'title_de', 'thumbnail')
    fieldsets = (
        (None, {'fields': ('time', 'icon_image')}),
        ('Deutsch', {'fields': ('title_de', 'description_de')}),
        ('Italiano', {'fields': ('title_it', 'description_it')}),
    )


@admin.register(TravelInfoCard)
class TravelInfoCardAdmin(SortableAdminMixin, admin.ModelAdmin):
    list_display = ('title_de',)
    fieldsets = (
        (None, {'fields': ('icon', 'icon_image')}),
        ('Deutsch', {'fields': ('title_de', 'body_de')}),
        ('Italiano', {'fields': ('title_it', 'body_it')}),
    )


class HotelRecommendationForm(forms.ModelForm):
    class Meta:
        model = HotelRecommendation
        fields = '__all__'
        widgets = {
            'description_de': forms.Textarea(attrs={'rows': 3, 'cols': 60}),
            'description_it': forms.Textarea(attrs={'rows': 3, 'cols': 60}),
        }


@admin.register(HotelRecommendation)
class HotelRecommendationAdmin(SortableAdminMixin, admin.ModelAdmin):
    form = HotelRecommendationForm
    list_display = ('name', 'url')
    fieldsets = (
        (None, {'fields': ('name', 'url')}),
        ('Deutsch', {'fields': ('description_de',)}),
        ('Italiano', {'fields': ('description_it',)}),
    )


@admin.register(FAQItem)
class FAQItemAdmin(SortableAdminMixin, admin.ModelAdmin):
    list_display = ('question_de',)
    fieldsets = (
        ('Deutsch', {'fields': ('question_de', 'answer_de')}),
        ('Italiano', {'fields': ('question_it', 'answer_it')}),
    )


@admin.register(StoryItem)
class StoryItemAdmin(SortableAdminMixin, ThumbnailAdminMixin, admin.ModelAdmin):
    list_display = ('title_de', 'thumbnail')
    fieldsets = (
        (None, {'fields': ('image',)}),
        ('Deutsch', {'fields': ('date_label_de', 'title_de', 'text_de')}),
        ('Italiano', {'fields': ('date_label_it', 'title_it', 'text_it')}),
    )


@admin.register(ContactPerson)
class ContactPersonAdmin(SortableAdminMixin, ThumbnailAdminMixin, admin.ModelAdmin):
    image_field = 'photo'
    list_display = ('name', 'phone', 'email', 'thumbnail')
    fieldsets = (
        (None, {'fields': ('name', 'phone', 'email', 'photo')}),
        ('Deutsch', {'fields': ('role_de',)}),
        ('Italiano', {'fields': ('role_it',)}),
    )


def _meal_admin_choices():
    """Menü-Optionen aus dem RSVP-Formular (Erwachsene + Kinder, ohne Duplikate)."""
    from .forms import RSVPForm

    seen, choices = set(), [('', '–')]
    for value, label in RSVPForm.MEAL_CHOICES + RSVPForm.CHILD_MEAL_CHOICES:
        if value and value not in seen:
            seen.add(value)
            choices.append((value, label))
    return choices


class RSVPGuestAdminForm(forms.ModelForm):
    """Menü als Dropdown statt Freitext, damit die Zählung im Dashboard stimmt."""

    meal = forms.ChoiceField(label='Menüwahl', required=False)

    class Meta:
        model = RSVPGuest
        fields = ('name', 'is_child', 'age', 'meal', 'allergies')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = _meal_admin_choices()
        # Einen bereits gespeicherten, unbekannten Wert nicht stillschweigend verlieren
        current = self.instance.meal if self.instance and self.instance.pk else ''
        if current and current not in dict(choices):
            choices.append((current, current))
        self.fields['meal'].choices = choices


class RSVPGuestInline(admin.TabularInline):
    model = RSVPGuest
    form = RSVPGuestAdminForm
    extra = 0
    fields = ('name', 'is_child', 'age', 'meal', 'allergies')


def rsvp_stats():
    """Kennzahlen für das Anmeldungs-Dashboard (nur lesend)."""
    guests = RSVPGuest.objects.all()

    def meal_counts(qs):
        rows = qs.values('meal').annotate(n=Count('id')).order_by('-n', 'meal')
        return [{'meal': r['meal'] or '(keine Angabe)', 'count': r['n']} for r in rows]

    adults = guests.filter(is_child=False)
    children = guests.filter(is_child=True)

    # Gesamt-Menüzählung über Erwachsene + Kinder
    totals = {}
    for row in guests.values('meal').annotate(n=Count('id')):
        totals[row['meal'] or '(keine Angabe)'] = row['n']
    adult_map = {r['meal']: r['count'] for r in meal_counts(adults)}
    child_map = {r['meal']: r['count'] for r in meal_counts(children)}
    meals = [
        {
            'meal': meal,
            'adults': adult_map.get(meal, 0),
            'children': child_map.get(meal, 0),
            'total': total,
        }
        for meal, total in sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    return {
        'submissions': RSVPSubmission.objects.count(),
        'persons': guests.count(),
        'adults': adults.count(),
        'children': children.count(),
        'allergies': guests.exclude(allergies='').count(),
        'meals': meals,
    }


def build_rsvp_workbook():
    """Erstellt die Excel-Datei mit Personenliste, Anmeldungen und Übersicht."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='4A5D4F')

    def write_sheet(ws, headers, rows, widths):
        ws.append(headers)
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(vertical='center')
        for row in rows:
            ws.append(row)
        for i, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(i)].width = width
        ws.freeze_panes = 'A2'
        if rows:
            ws.auto_filter.ref = ws.dimensions

    def local(dt):
        # Excel kennt keine Zeitzonen → lokale Zeit ohne tzinfo
        return timezone.localtime(dt).replace(tzinfo=None) if dt else None

    wb = Workbook()

    # ---- Blatt 1: Personenliste (eine Zeile pro Person) ----
    ws = wb.active
    ws.title = 'Personenliste'
    guests = (
        RSVPGuest.objects.select_related('submission')
        .order_by('submission__name', 'submission_id', 'is_child', 'id')
    )
    person_rows = [
        [
            idx,
            g.name,
            'Kind' if g.is_child else 'Erwachsen',
            g.age,
            g.meal,
            g.allergies,
            g.submission.name,
            g.submission.email,
            local(g.submission.submitted_at),
        ]
        for idx, g in enumerate(guests, start=1)
    ]
    write_sheet(
        ws,
        ['Nr.', 'Name', 'Typ', 'Alter', 'Menü', 'Allergien / Unverträglichkeiten',
         'Angemeldet von', 'E-Mail', 'Eingegangen am'],
        person_rows,
        [6, 28, 12, 10, 16, 36, 28, 32, 18],
    )
    for cell in ws['I'][1:]:
        cell.number_format = 'DD.MM.YYYY HH:MM'

    # ---- Blatt 2: Anmeldungen (eine Zeile pro Anmeldung) ----
    ws = wb.create_sheet('Anmeldungen')
    submissions = RSVPSubmission.objects.order_by('submitted_at')
    write_sheet(
        ws,
        ['Anmeldende Person', 'E-Mail', 'Erwachsene', 'Kinder', 'Personen gesamt',
         'Nachricht', 'Eingegangen am'],
        [
            [s.name, s.email, s.no_of_guests, s.no_of_children,
             s.no_of_guests + s.no_of_children, s.message, local(s.submitted_at)]
            for s in submissions
        ],
        [28, 32, 12, 10, 16, 50, 18],
    )
    for cell in ws['G'][1:]:
        cell.number_format = 'DD.MM.YYYY HH:MM'

    # ---- Blatt 3: Übersicht ----
    ws = wb.create_sheet('Übersicht')
    stats = rsvp_stats()
    summary = [
        ['Anmeldungen', stats['submissions']],
        ['Personen gesamt', stats['persons']],
        ['Erwachsene', stats['adults']],
        ['Kinder', stats['children']],
        ['Personen mit Allergien', stats['allergies']],
    ]
    write_sheet(ws, ['Kennzahl', 'Anzahl'], summary, [28, 14])
    ws.append([])
    start = ws.max_row + 1
    ws.append(['Menü', 'Erwachsene', 'Kinder', 'Gesamt'])
    for cell in ws[start]:
        cell.font = header_font
        cell.fill = header_fill
    for m in stats['meals']:
        ws.append([m['meal'], m['adults'], m['children'], m['total']])
    ws.column_dimensions['C'].width = 10
    ws.column_dimensions['D'].width = 10
    ws.auto_filter.ref = None

    return wb


@admin.register(RSVPSubmission)
class RSVPSubmissionAdmin(admin.ModelAdmin):
    change_list_template = 'admin/sitecontent/rsvpsubmission/change_list.html'
    list_display = ('name', 'email', 'no_of_guests', 'no_of_children', 'submitted_at')
    list_filter = ('submitted_at',)
    search_fields = ('name', 'email')
    readonly_fields = ('submitted_at',)
    inlines = [RSVPGuestInline]

    def has_add_permission(self, request):
        return False

    def save_related(self, request, form, formsets, change):
        """Hält 'Anzahl Gäste/Kinder' nach dem Bearbeiten der Gäste synchron."""
        super().save_related(request, form, formsets, change)
        obj = form.instance
        adults = obj.guests.filter(is_child=False).count()
        children = obj.guests.filter(is_child=True).count()
        if (obj.no_of_guests, obj.no_of_children) != (adults, children):
            obj.no_of_guests = adults
            obj.no_of_children = children
            obj.save(update_fields=['no_of_guests', 'no_of_children'])

    def get_urls(self):
        custom = [
            path(
                'export/',
                self.admin_site.admin_view(self.export_excel),
                name='sitecontent_rsvpsubmission_export',
            ),
        ]
        return custom + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['rsvp_stats'] = rsvp_stats()
        return super().changelist_view(request, extra_context)

    def export_excel(self, request):
        if not self.has_view_permission(request):
            raise PermissionDenied
        wb = build_rsvp_workbook()
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        filename = f"anmeldungen_{timezone.localdate():%Y-%m-%d}.xlsx"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        wb.save(response)
        return response
