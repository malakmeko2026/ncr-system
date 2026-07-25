$(document).ready(function() {
    $('.select2').select2({
        theme: 'bootstrap-5'
    });

    setTimeout(function() {
        $('.alert').fadeOut('slow');
    }, 5000);
});
