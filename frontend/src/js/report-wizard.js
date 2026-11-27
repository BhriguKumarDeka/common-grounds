export function reportWizard() {
  return {
    step: Number(document.querySelector('[data-initial-report-step]')?.dataset.initialReportStep || 1),
    totalSteps: 4,
    mapPickerActive: false,
    mapInited: false,

    nextStep() {
      if (!this.validateStep(this.step)) return;
      if (this.step < this.totalSteps) this.goToStep(this.step + 1);
    },

    prevStep() {
      if (this.step > 1) this.goToStep(this.step - 1);
    },

    goToStep(step) {
      this.step = step;
      this.$nextTick(() => {
        const heading = this.$root.querySelector(`[data-report-step="${step}"] h3`);
        heading?.focus({ preventScroll: true });
      });
    },

    validateStep(step, showMessage = true) {
      const panel = this.$root.querySelector(`[data-report-step="${step}"]`);
      if (!panel) return true;
      for (const field of panel.querySelectorAll('input, select, textarea')) {
        if (field.willValidate && !field.checkValidity()) {
          if (showMessage) {
            field.reportValidity();
            field.focus();
          }
          return false;
        }
      }
      return true;
    },

    submitReport(event) {
      for (let target = 1; target <= this.totalSteps; target += 1) {
        if (!this.validateStep(target, false)) {
          this.goToStep(target);
          this.$nextTick(() => {
            this.$root.querySelector(`[data-report-step="${target}"] :invalid`)?.reportValidity();
          });
          return;
        }
      }
      event.target.submit();
    },

    toggleMap() {
      this.mapPickerActive = !this.mapPickerActive;
      if (this.mapPickerActive && !this.mapInited) {
        this.$nextTick(() => {
          if (window.initLocationPicker) {
            window.initLocationPicker('wizard-map-picker', 'id_latitude', 'id_longitude');
            this.mapInited = true;
          }
        });
      }
    },
  };
}
